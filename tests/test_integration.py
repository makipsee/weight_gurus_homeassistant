"""Tests for weight_gurus."""
from homeassistant.config_entries import ConfigEntryState, SOURCE_USER, SOURCE_REAUTH
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.weight_gurus.const import (
    API_LOGIN_URL, API_OPERATIONS_URL, DOMAIN,
)

CREDS = {"email": "me@example.com", "password": "pw"}
LOGIN = {
    "accessToken": "tok",
    "expiresAt": "2030-01-01T00:00:00Z",
    "account": {
        "email": "me@example.com", "firstName": "Jane", "lastName": "Doe",
        "height": 665, "activityLevel": "normal", "weightUnit": "lbs",
        "goalWeight": 1500, "initialWeight": 1800,
    },
}
OPS = {"operations": [
    {"entryTimestamp": "2026-12-01T12:00:00.000Z", "weight": 1600, "bmi": 250, "bodyFat": None, "muscleMass": None, "water": None},
    {"entryTimestamp": "2026-12-10T12:00:00.000Z", "weight": 1580, "bmi": 245, "bodyFat": 220, "muscleMass": None, "water": None},
]}


def mock_ok(aioclient_mock):
    aioclient_mock.post(API_LOGIN_URL, json=LOGIN)
    aioclient_mock.get(API_OPERATIONS_URL, json=OPS)


async def test_setup_and_sensors(hass, aioclient_mock):
    mock_ok(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data=CREDS)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    states = {s.entity_id: s for s in hass.states.async_all("sensor")}
    by_name = {s.name: s for s in states.values()}
    w = by_name["Weight Gurus Jane Doe Weight"]
    assert w.state == "158.0"
    assert w.attributes["unit_of_measurement"] == "lbs"
    assert w.attributes["height"] == "66.5"
    # Long-term statistics (and the history import) require a state class.
    assert w.attributes["state_class"] == "measurement"
    assert by_name["Weight Gurus Jane Doe BMI"].attributes["state_class"] == "measurement"
    assert by_name["Weight Gurus Jane Doe Body Fat"].state == "22.0"
    assert "Weight Gurus Jane Doe Muscle Mass" not in by_name  # no data -> no entity
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_auth_failure_triggers_reauth(hass, aioclient_mock):
    aioclient_mock.post(API_LOGIN_URL, status=401)
    entry = MockConfigEntry(domain=DOMAIN, data=CREDS)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(f["context"]["source"] == SOURCE_REAUTH for f in hass.config_entries.flow.async_progress())


async def test_connection_error_retries(hass, aioclient_mock):
    import aiohttp
    aioclient_mock.post(API_LOGIN_URL, exc=aiohttp.ClientError)
    entry = MockConfigEntry(domain=DOMAIN, data=CREDS)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_user_flow(hass, aioclient_mock):
    mock_ok(aioclient_mock)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], CREDS)
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"] == CREDS
    # duplicate
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], CREDS)
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "already_configured"


async def test_user_flow_bad_password(hass, aioclient_mock):
    aioclient_mock.post(API_LOGIN_URL, status=401)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], CREDS)
    assert r["type"] is FlowResultType.FORM and r["errors"] == {"base": "invalid_auth"}


async def test_reauth_flow(hass, aioclient_mock):
    mock_ok(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data=CREDS, unique_id="me@example.com")
    entry.add_to_hass(hass)
    r = await entry.start_reauth_flow(hass)
    assert r["step_id"] == "reauth_confirm"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"password": "new"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "reauth_successful"
    assert entry.data["password"] == "new"


async def test_import_history(hass, aioclient_mock):
    from datetime import datetime, timezone
    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.statistics import statistics_during_period
    from pytest_homeassistant_custom_component.components.recorder.common import (
        async_wait_recording_done,
    )

    aioclient_mock.post(API_LOGIN_URL, json=LOGIN)
    aioclient_mock.get(API_OPERATIONS_URL, json={"operations": [
        # before start_date: must be ignored
        {"entryTimestamp": "2026-07-01T12:00:00.000Z", "weight": 2500, "bmi": 300, "bodyFat": 300, "muscleMass": None, "water": None},
        {"entryTimestamp": "2026-07-20T12:05:00.000Z", "weight": 2400, "bmi": 290, "bodyFat": 290, "muscleMass": None, "water": None},
        # two readings in the same hour -> one bucket
        {"entryTimestamp": "2026-07-21T07:10:00.000Z", "weight": 2300, "bmi": None, "bodyFat": None, "muscleMass": None, "water": None},
        {"entryTimestamp": "2026-07-21T07:50:00.000Z", "weight": 2310, "bmi": None, "bodyFat": None, "muscleMass": None, "water": None},
    ]})
    entry = MockConfigEntry(domain=DOMAIN, data=CREDS)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.services.async_call(
        DOMAIN, "import_history", {"start_date": "2026-07-19"},
        blocking=True, return_response=True,
    )
    await async_wait_recording_done(hass)
    pts = result["hourly_points_imported"]
    assert pts["sensor.weight_gurus_jane_doe_weight"] == 2
    assert pts["sensor.weight_gurus_jane_doe_bmi"] == 1
    assert "sensor.weight_gurus_jane_doe_muscle_mass" not in pts

    stats = await get_instance(hass).async_add_executor_job(
        statistics_during_period, hass,
        datetime(2026, 7, 1, tzinfo=timezone.utc), None,
        {"sensor.weight_gurus_jane_doe_weight"}, "hour", None, {"mean", "min", "max"},
    )
    rows = stats["sensor.weight_gurus_jane_doe_weight"]
    assert [round(r["mean"], 2) for r in rows] == [240.0, 230.5]
    assert rows[1]["min"] == 230.0 and rows[1]["max"] == 231.0


async def test_import_history_not_set_up(hass):
    import pytest
    from homeassistant.exceptions import ServiceValidationError
    from custom_components.weight_gurus import async_setup

    await async_setup(hass, {})
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "import_history", {}, blocking=True)


async def test_rejected_token_is_not_reauth(hass, aioclient_mock):
    """A rejected operations call after a good login must not trigger reauth."""
    aioclient_mock.post(API_LOGIN_URL, json=LOGIN)
    aioclient_mock.get(API_OPERATIONS_URL, status=401)
    entry = MockConfigEntry(domain=DOMAIN, data=CREDS)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not any(
        f["context"]["source"] == SOURCE_REAUTH
        for f in hass.config_entries.flow.async_progress()
    )


async def test_rejected_token_retries_login(monkeypatch):
    """Rejected tokens are retried with fresh logins until the attempts run out."""
    from custom_components.weight_gurus.api import (
        ApiClientCommunicationError, WeightGurusApiClient,
    )
    import pytest

    slept = []

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr("custom_components.weight_gurus.api.asyncio.sleep", fake_sleep)

    class Resp:
        def __init__(self, status, body):
            self.status, self._body = status, body
        def raise_for_status(self):
            pass
        async def json(self, content_type=None):
            return self._body

    class Session:
        def __init__(self, op_statuses):
            self.op_statuses, self.logins = list(op_statuses), 0
        async def post(self, url, **kw):
            self.logins += 1
            return Resp(200, LOGIN)
        async def get(self, url, **kw):
            status = self.op_statuses.pop(0)
            return Resp(status, OPS)

    ok = Session([401, 200])
    data = await WeightGurusApiClient("a", "b", ok).async_get_data()
    assert data["weight"] == 1580 and ok.logins == 2
    assert slept == [2]

    slept.clear()
    late = Session([401, 401, 200])
    data = await WeightGurusApiClient("a", "b", late).async_get_data()
    assert data["weight"] == 1580 and late.logins == 3
    assert slept == [2, 5]

    slept.clear()
    bad = Session([401, 401, 403])
    with pytest.raises(ApiClientCommunicationError, match="HTTP 403"):
        await WeightGurusApiClient("a", "b", bad).async_get_data()
    assert bad.logins == 3 and slept == [2, 5]


async def test_short_outage_keeps_last_data(hass, aioclient_mock):
    """A few failed polls keep sensors available; a longer run marks them unavailable."""
    from datetime import timedelta
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    from custom_components.weight_gurus.const import (
        DATA_COORDINATOR_UPDATE_INTERVAL, TOLERATED_UPDATE_FAILURES,
    )

    mock_ok(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data=CREDS)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    weight = "sensor.weight_gurus_jane_doe_weight"
    assert hass.states.get(weight).state == "158.0"

    import aiohttp
    aioclient_mock.clear_requests()
    aioclient_mock.post(API_LOGIN_URL, exc=aiohttp.ClientError)
    now = dt_util.utcnow()
    for i in range(1, TOLERATED_UPDATE_FAILURES + 1):
        async_fire_time_changed(hass, now + DATA_COORDINATOR_UPDATE_INTERVAL * i + timedelta(seconds=1))
        await hass.async_block_till_done()
        assert hass.states.get(weight).state == "158.0"

    async_fire_time_changed(
        hass, now + DATA_COORDINATOR_UPDATE_INTERVAL * (TOLERATED_UPDATE_FAILURES + 1) + timedelta(seconds=1)
    )
    await hass.async_block_till_done()
    assert hass.states.get(weight).state == "unavailable"

    # Recovery resets the counter.
    aioclient_mock.clear_requests()
    mock_ok(aioclient_mock)
    async_fire_time_changed(
        hass, now + DATA_COORDINATOR_UPDATE_INTERVAL * (TOLERATED_UPDATE_FAILURES + 2) + timedelta(seconds=1)
    )
    await hass.async_block_till_done()
    assert hass.states.get(weight).state == "158.0"
    assert entry.runtime_data._consecutive_failures == 0
