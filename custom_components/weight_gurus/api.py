"""weight_gurus API."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD

from .const import (
    LOGGER,
    API_LOGIN_URL,
    API_OPERATIONS_URL,
    ATTR_ENTRY_TIMESTAMP,
    ATTR_KEYS,
)

TIMEOUT = 10


class ApiClientError(Exception):
    """Base API client exception."""


# Backwards-compatible alias for the name used by earlier versions.
ApiClientException = ApiClientError


class ApiClientAuthenticationError(ApiClientError):
    """Credentials were rejected."""


class ApiClientCommunicationError(ApiClientError):
    """The API could not be reached or returned something unexpected."""


class _TokenRejectedError(Exception):
    """The operations endpoint refused the access token."""

    def __init__(self, status: int) -> None:
        super().__init__(status)
        self.status = status


class WeightGurusApiClient:
    """Client for the Weight Gurus API."""

    # Seconds to wait before each retry after a freshly issued token is
    # rejected. Weight Gurus sometimes refuses a brand-new token for a moment
    # (it is accepted a few seconds later), so retrying immediately fails too.
    RETRY_DELAYS: tuple[float, ...] = (2, 5)

    def __init__(
        self, email: str, password: str, session: aiohttp.ClientSession
    ) -> None:
        """Initialize the API client."""
        self._email = email
        self._password = password
        self._session = session
        self._lock = asyncio.Lock()

    async def _async_fetch(self) -> tuple[dict[str, Any], dict[str, Any]]:
        """Log in and fetch the raw operations payload.

        Requests are serialized, because overlapping logins on one account can
        invalidate each other's tokens. If a fresh token is rejected, wait a
        moment and log in again (see RETRY_DELAYS); when every attempt is
        rejected, it is reported as a communication problem (not as bad
        credentials, which only a failed login indicates).
        """
        attempts = len(self.RETRY_DELAYS) + 1
        async with self._lock:
            try:
                for attempt in range(1, attempts + 1):
                    async with asyncio.timeout(TIMEOUT):
                        account, token = await self._async_login()
                        try:
                            data = await self._async_get_operations(token)
                        except _TokenRejectedError as err:
                            if attempt == attempts:
                                raise ApiClientCommunicationError(
                                    "Weight Gurus rejected a fresh access token "
                                    f"(HTTP {err.status})"
                                ) from err
                            delay = self.RETRY_DELAYS[attempt - 1]
                            LOGGER.debug(
                                "Access token rejected (HTTP %s), logging in "
                                "again in %ss (attempt %s of %s)",
                                err.status,
                                delay,
                                attempt + 1,
                                attempts,
                            )
                        else:
                            return account, data
                    # Wait outside the per-request timeout.
                    await asyncio.sleep(delay)
            except TimeoutError as err:
                raise ApiClientCommunicationError(
                    "Timeout talking to Weight Gurus"
                ) from err
            except aiohttp.ClientError as err:
                raise ApiClientCommunicationError(
                    f"Error talking to Weight Gurus: {err}"
                ) from err
        raise ApiClientCommunicationError("Unreachable")  # pragma: no cover

    async def async_get_data(self) -> dict[str, Any]:
        """Log in, fetch operations and return the merged latest values."""
        account, data = await self._async_fetch()
        return self._merge_latest(account, data)

    async def async_get_history(self) -> list[dict[str, Any]]:
        """Return every raw measurement (operation) on the account."""
        _, data = await self._async_fetch()
        try:
            return list(data["operations"])
        except (KeyError, TypeError) as err:
            raise ApiClientCommunicationError(
                "Unexpected response from Weight Gurus"
            ) from err

    async def _async_login(self) -> tuple[dict[str, Any], str]:
        """Return (account dict, access token)."""
        response = await self._session.post(
            API_LOGIN_URL,
            data={CONF_EMAIL: self._email, CONF_PASSWORD: self._password},
        )
        if response.status in (400, 401, 403):
            raise ApiClientAuthenticationError("Invalid email or password")
        response.raise_for_status()
        body = await response.json(content_type=None)
        try:
            return body["account"], body["accessToken"]
        except (KeyError, TypeError) as err:
            raise ApiClientAuthenticationError(
                "Login response did not contain an access token"
            ) from err

    async def _async_get_operations(self, token: str) -> dict[str, Any]:
        """Fetch the list of operations (measurements)."""
        response = await self._session.get(
            API_OPERATIONS_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json, text/plain, */*",
            },
        )
        if response.status in (401, 403):
            raise _TokenRejectedError(response.status)
        response.raise_for_status()
        return await response.json(content_type=None)

    @staticmethod
    def _merge_latest(account: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """Merge account info with the most recent non-empty value of each key."""
        try:
            operations = sorted(
                data["operations"],
                key=lambda op: op.get(ATTR_ENTRY_TIMESTAMP) or "",
                reverse=True,
            )
        except (KeyError, TypeError) as err:
            raise ApiClientCommunicationError(
                "Unexpected response from Weight Gurus"
            ) from err

        latest: dict[str, Any] = {}
        for key in ATTR_KEYS:
            latest[key] = None
            latest[f"{key}_{ATTR_ENTRY_TIMESTAMP}"] = None
            for op in operations:
                if op.get(key):
                    latest[key] = op[key]
                    latest[f"{key}_{ATTR_ENTRY_TIMESTAMP}"] = op.get(ATTR_ENTRY_TIMESTAMP)
                    break
        return {**account, **latest}
