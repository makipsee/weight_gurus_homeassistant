"""Import historical Weight Gurus readings into long-term statistics."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    STATISTIC_UNIT_TO_UNIT_CONVERTER,
    async_import_statistics,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import ATTR_ENTRY_TIMESTAMP, ATTR_KEYS, DOMAIN, SENSOR


def build_hourly_statistics(
    operations: list[dict[str, Any]], key: str, start: datetime | None
) -> list[StatisticData]:
    """Group readings of ``key`` into hourly buckets (mean/min/max)."""
    buckets: dict[datetime, list[float]] = defaultdict(list)
    for op in operations:
        value = op.get(key)
        ts = dt_util.parse_datetime(op.get(ATTR_ENTRY_TIMESTAMP) or "")
        if not value or ts is None:
            continue
        ts = dt_util.as_utc(ts)
        if start is not None and ts < start:
            continue
        buckets[ts.replace(minute=0, second=0, microsecond=0)].append(value / 10)
    return [
        StatisticData(
            start=hour, mean=sum(vals) / len(vals), min=min(vals), max=max(vals)
        )
        for hour, vals in sorted(buckets.items())
    ]


def import_operations(
    hass: HomeAssistant,
    entry_id: str,
    operations: list[dict[str, Any]],
    start: datetime | None,
) -> dict[str, int]:
    """Queue statistics imports for each sensor; return points per entity."""
    registry = er.async_get(hass)
    imported: dict[str, int] = {}
    for key in ATTR_KEYS:
        entity_id = registry.async_get_entity_id(SENSOR, DOMAIN, f"{entry_id}_{key}")
        if entity_id is None:
            continue
        stats = build_hourly_statistics(operations, key, start)
        if not stats:
            continue
        state = hass.states.get(entity_id)
        unit = state.attributes.get("unit_of_measurement") if state else None
        converter = STATISTIC_UNIT_TO_UNIT_CONVERTER.get(unit)
        metadata = StatisticMetaData(
            mean_type=StatisticMeanType.ARITHMETIC,
            has_sum=False,
            name=None,
            source="recorder",
            statistic_id=entity_id,
            unit_class=converter.UNIT_CLASS if converter else None,
            unit_of_measurement=unit,
        )
        async_import_statistics(hass, metadata, stats)
        imported[entity_id] = len(stats)
    return imported
