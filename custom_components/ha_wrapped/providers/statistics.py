"""S1: recorder helpers, processed in bounded chunks on its executor."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import math
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import statistics as recorder_statistics
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import AreaConverter, PowerConverter, VolumeConverter

from custom_components.ha_wrapped.engine.types import Capability, PeriodContext, Statistic
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.work import async_recorder, work_checkpoint

from .access import SourcePolicy

BATCH_SIZE = 32
CHUNK_DAYS = 7
BATTERY_RISE = 40
CUMULATIVE = frozenset({"energy", "steps", "volume", "area", "vacuum_area"})
CANONICAL_UNITS = {"energy": "kWh", "temperature": "°C", "power": "W", "volume": "m³", "area": "m²"}


def _number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    return None


def statistic_kind(unit: str, device_class: str, statistic_id: str) -> str:
    """Classify known units; stale statistic IDs remain eligible."""
    hint = f"{device_class} {statistic_id}".lower()
    if unit.lower() in {"steps", "step"}:
        return "steps"
    if unit in {"Wh", "kWh", "MWh"}:
        return "energy"
    if unit in {"°C", "°F", "K"}:
        return "temperature"
    for converter, kind in (
        (PowerConverter, "power"),
        (VolumeConverter, "volume"),
        (AreaConverter, "area"),
    ):
        if unit in converter.VALID_UNITS:
            return kind
    if unit == "%":
        return "battery" if "battery" in hint else "humidity" if "humidity" in hint else ""
    return "co2" if unit == "ppm" and ("carbon_dioxide" in hint or "co2" in hint) else ""


class StatisticsProvider:
    """Read long-term hourly statistics without materialising a whole year."""

    id = "S1"

    def __init__(self, hass: HomeAssistant, policy: SourcePolicy | None = None) -> None:
        """Bind to the home's recorder and registries."""
        self.hass = hass
        self.policy = policy or SourcePolicy()

    async def collect(self, ctx: PeriodContext) -> None:
        """Probe metadata, then reduce batches off the event loop."""
        if (ctx.scope, ctx.user_id) != (self.policy.scope, self.policy.user_id):
            raise PermissionDeniedError("other_user")
        metadata = await async_recorder(
            self.hass, recorder_statistics.list_statistic_ids, self.hass
        )
        registry = er.async_get(self.hass)
        vacuum_devices = {
            entity.device_id
            for entity in registry.entities.values()
            if entity.domain == "vacuum"
            and entity.device_id
            and entity.device_id not in self.policy.blocked_devices
            and self.policy.allows(entity.entity_id)
        }
        selected: dict[str, Statistic] = {}
        configured_energy = {
            statistic_id for ids in ctx.inputs.energy.values() for statistic_id in ids
        }
        for meta in sorted(metadata, key=lambda item: item["statistic_id"]):
            sid = str(meta["statistic_id"])
            if not self.policy.allows(sid):
                continue
            if self.policy.scope == "user" and self.policy.owners.get(sid) != self.policy.user_id:
                continue
            entity = registry.async_get(sid)
            if self.policy.has_user_exclusions and entity is None and sid not in configured_energy:
                ctx.inputs.unavailable["S1.privacy"] = (
                    "Historical statistics without current ownership metadata are omitted "
                    "while user exclusions apply, except configured household energy meters."
                )
                continue
            unit = str(meta.get("statistics_unit_of_measurement") or "")
            kind = statistic_kind(
                unit,
                str(entity.device_class or entity.original_device_class or "") if entity else "",
                sid,
            )
            if not kind or (kind in CUMULATIVE and not meta.get("has_sum")):
                continue
            kind = self._area_kind(kind, entity, vacuum_devices)
            if not kind:
                continue
            if (ctx.scope == "home" and kind == "steps") or (
                ctx.scope == "user" and kind not in {"steps", "battery"}
            ):
                continue
            selected[sid] = Statistic(
                sid,
                str(
                    meta.get("name")
                    or (entity.name or entity.original_name if entity else "")
                    or sid
                ),
                "m²" if kind == "vacuum_area" else CANONICAL_UNITS.get(kind, unit),
                kind,
            )
        ids = list(selected)
        for offset in range(0, len(ids), BATCH_SIZE):
            batch = {sid: selected[sid] for sid in ids[offset : offset + BATCH_SIZE]}
            # One preceding hour supplies the cumulative-sum baseline. Never count it as coverage.
            start = ctx.period.start - timedelta(hours=1)
            while start < ctx.period.end:
                end = min(start + timedelta(days=CHUNK_DAYS), ctx.period.end)
                await async_recorder(self.hass, self._reduce, ctx, batch, start, end)
                await asyncio.sleep(0)
                start = end
        ctx.inputs.statistics = {sid: item for sid, item in selected.items() if item.samples}
        if ctx.inputs.statistics:
            ctx.inputs.capabilities.add(Capability.STATISTICS)
        else:
            ctx.inputs.unavailable[self.id] = "No supported statistics in this period."

    @staticmethod
    def _area_kind(kind: str, entity: er.RegistryEntry | None, devices: set[str]) -> str:
        if kind != "area":
            return kind
        return "vacuum_area" if entity and entity.device_id in devices else ""

    def _reduce(
        self, ctx: PeriodContext, batch: dict[str, Statistic], start: datetime, end: datetime
    ) -> None:
        rows = recorder_statistics.statistics_during_period(
            self.hass,
            start,
            end,
            set(batch),
            "hour",
            CANONICAL_UNITS,
            {"sum", "mean", "min", "max"},
        )
        timezone = ZoneInfo(ctx.period.timezone)
        for sid, values in rows.items():
            stat = batch[sid]
            for row in values:
                work_checkpoint()
                stamp = dt_util.utc_from_timestamp(float(row["start"]))
                summed = _number(row.get("sum"))
                if stamp < ctx.period.start:
                    stat.previous_sum = summed
                    continue
                if stamp >= ctx.period.end or not any(
                    _number(row.get(key)) is not None for key in ("sum", "mean", "min", "max")
                ):
                    continue
                if stat.kind in CUMULATIVE and stat.previous_sum is None:
                    # A single cumulative reading is a baseline, not measured consumption.
                    stat.previous_sum = summed
                    continue
                stat.first = stat.first or stamp
                stat.last = stamp + timedelta(hours=1)
                stat.samples += 1
                if summed is not None:
                    if stat.previous_sum is not None:
                        # HA's `sum` already accounts for total_increasing meter resets.
                        delta = max(0.0, summed - stat.previous_sum)
                        stat.total += delta
                        month = stamp.astimezone(timezone).strftime("%Y-%m")
                        stat.months[month] = stat.months.get(month, 0.0) + delta
                    stat.previous_sum = summed
                low, high = _number(row.get("min")), _number(row.get("max"))
                if low is not None and (stat.minimum is None or low < stat.minimum):
                    stat.minimum, stat.minimum_at = low, stamp
                if high is not None and (stat.maximum is None or high > stat.maximum):
                    stat.maximum, stat.maximum_at = high, stamp
                mean = _number(row.get("mean"))
                if mean is not None:
                    if (
                        stat.kind == "battery"
                        and stat.previous_mean is not None
                        and stat.previous_at == stamp - timedelta(hours=1)
                        and mean - stat.previous_mean >= BATTERY_RISE
                    ):
                        stat.battery_rises += 1
                    stat.previous_mean, stat.previous_at = mean, stamp
