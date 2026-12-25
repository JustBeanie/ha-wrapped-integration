"""S1: recorder helpers, processed in bounded chunks on its executor."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta, tzinfo
import math
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import AreaConverter, PowerConverter, VolumeConverter

from custom_components.ha_wrapped.checkpoints import CheckpointSession, digest
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Inputs,
    Period,
    PeriodContext,
    Statistic,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.work import async_pace, async_recorder, work_checkpoint

from . import recorder_helpers as recorder_statistics
from .access import SourcePolicy
from .statistics_checkpoints import encode, months, restore

BATCH_SIZE = 32
CHUNK_DAYS = 7
BATTERY_RISE = 40
CUMULATIVE = frozenset({"energy", "steps", "volume", "area", "vacuum_area"})
# Configured meters compared with the same window a year earlier.
COMPARED_GROUPS = ("import", "export", "solar", "gas", "water")
FEBRUARY, LEAP_DAY = 2, 29
CANONICAL_UNITS = {"energy": "kWh", "temperature": "°C", "power": "W", "volume": "m³", "area": "m²"}


def _number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    return None


def _statistic_name(
    hass: HomeAssistant, statistic_id: str, meta: dict[str, Any], entity: er.RegistryEntry | None
) -> str:
    """Prefer the full friendly name: an entity's own name ("Power") omits its device."""
    if (state := hass.states.get(statistic_id)) is not None and state.name != statistic_id:
        return str(state.name)
    return str(
        meta.get("name") or (entity.name or entity.original_name if entity else "") or statistic_id
    )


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


def _reduce_mean(
    stat: Statistic, mean: float, stamp: datetime, timezone: tzinfo, *, outdoor: bool
) -> None:
    """Count battery charges and keep outdoor daily temperature sums from one hourly mean."""
    if (
        stat.kind == "battery"
        and stat.previous_mean is not None
        and stat.previous_at == stamp - timedelta(hours=1)
        and mean - stat.previous_mean >= BATTERY_RISE
    ):
        stat.battery_rises += 1
    stat.previous_mean, stat.previous_at = mean, stamp
    if stat.kind == "temperature" and outdoor:
        day = stamp.astimezone(timezone).date().isoformat()
        total, hours = stat.days.get(day, (0.0, 0))
        stat.days[day] = (total + mean, hours + 1)


def prior_year(period: Period) -> Period:
    """Shift a window back one year on the home's local calendar (29 February -> 28th)."""
    zone = period.zone

    def back(moment: datetime) -> datetime:
        local = moment.astimezone(zone)
        day = 28 if (local.month, local.day) == (FEBRUARY, LEAP_DAY) else local.day
        return local.replace(year=local.year - 1, day=day).astimezone(UTC)

    return Period(back(period.start), back(period.end), period.zone)


def comparison_windows(period: Period, now: datetime) -> tuple[Period, Period]:
    """Return the part of a window to compare, and the same span a year earlier.

    An unfinished period stops at its last complete hour, so a partial window is never
    set against a whole one.
    """
    full = prior_year(period)
    if period.end <= now:
        return period, full
    hour = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    current = Period(period.start, max(period.start, hour), period.zone)
    prior = prior_year(current)
    local = current.end.astimezone(period.zone)
    if (local.month, local.day) == (FEBRUARY, LEAP_DAY):
        # Last year has no such day: take the same number of hours, within the full window.
        end = min(full.end, prior.start + (current.end - current.start))
        prior = Period(prior.start, end, period.zone)
    return current, prior


class StatisticsProvider:
    """Read long-term hourly statistics without materialising a whole year."""

    id = "S1"

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy | None = None,
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Bind to the home's recorder and registries."""
        self.hass = hass
        self.policy = policy or SourcePolicy()
        self.checkpoints = checkpoints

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
        fingerprints: dict[str, object] = {}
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
                _statistic_name(self.hass, sid, meta, entity),
                "m²" if kind == "vacuum_area" else CANONICAL_UNITS.get(kind, unit),
                kind,
            )
            fingerprints[sid] = [
                unit,
                kind,
                bool(meta.get("has_sum")),
                bool(meta.get("has_mean")),
                str(meta.get("mean_type")),
                str(meta.get("source")),
                selected[sid].unit,
                ctx.inputs.temperature_places.get(sid, ""),
            ]
        await self._collect(ctx, selected, fingerprints)
        ctx.inputs.statistics = {sid: item for sid, item in selected.items() if item.samples}
        if ctx.inputs.statistics:
            ctx.inputs.capabilities.add(Capability.STATISTICS)
        else:
            ctx.inputs.unavailable[self.id] = "No supported statistics in this period."
        await self._collect_prior(ctx, fingerprints)

    async def _collect_prior(self, ctx: PeriodContext, fingerprints: dict[str, object]) -> None:
        """Reduce only the sources of compared cards over the same span a year earlier.

        Home reads configured meters plus the selected and per-area temperature sensors; My
        Wrapped reads the user's own step counters. The same chunked, budgeted reads and
        checkpoints as the current period are used, so the extra cost is bounded by those
        sources rather than every statistic.
        """
        if ctx.scope == "home":
            wanted = {sid for group in COMPARED_GROUPS for sid in ctx.inputs.energy.get(group, ())}
            wanted |= {*ctx.inputs.temperature_places, *ctx.inputs.area_temperatures}
        else:
            wanted = {sid for sid, item in ctx.inputs.statistics.items() if item.kind == "steps"}
        ids = sorted(wanted & ctx.inputs.statistics.keys())
        if not ids:
            return
        compared, earlier = comparison_windows(ctx.period, dt_util.utcnow())
        if earlier.end <= earlier.start:
            return
        # Placement decides whether outdoor daily means are kept, as in the current period.
        inputs = Inputs(temperature_places=ctx.inputs.temperature_places)
        prior = PeriodContext(earlier, inputs, ctx.scope, ctx.user_id)
        current = ctx.inputs.statistics
        selected = {
            sid: Statistic(sid, current[sid].name, current[sid].unit, current[sid].kind)
            for sid in ids
        }
        await self._collect(prior, selected, fingerprints)
        ctx.inputs.compared_period = compared
        ctx.inputs.prior_period = prior.period
        ctx.inputs.prior_statistics = {sid: item for sid, item in selected.items() if item.samples}
        ctx.inputs.unavailable.update(prior.inputs.unavailable)
        if len(ctx.inputs.prior_statistics) < len(ids):
            ctx.inputs.unavailable["S1.prior_year"] = (
                "Some meters or sensors have no statistics for the same window a year earlier, "
                "so their cards are not compared year over year."
            )

    async def _collect(
        self, ctx: PeriodContext, selected: dict[str, Statistic], fingerprints: dict[str, object]
    ) -> None:
        if not selected:
            return
        recorder = get_instance(self.hass)
        database = digest([recorder.db_url, recorder.schema_version])
        ids = list(selected)
        for month, month_start, month_end in months(ctx.period):
            cacheable = self.checkpoints if month_end <= dt_util.utcnow() else None
            saved = await cacheable.get(self.id, month) if cacheable else {}
            for offset in range(0, len(ids), BATCH_SIZE):
                batch: dict[str, Statistic] = {}
                inputs: dict[str, str] = {}
                for sid in ids[offset : offset + BATCH_SIZE]:
                    stat = selected[sid]
                    fingerprint = digest(
                        [database, ctx.period.as_dict(), fingerprints[sid], encode(stat)]
                    )
                    item = saved.get(sid)
                    if (
                        isinstance(item, dict)
                        and item.get("input") == fingerprint
                        and item.get("output") == digest(item.get("data"))
                        and (restored := restore(stat, item.get("data"))) is not None
                    ):
                        selected[sid] = restored
                    else:
                        batch[sid], inputs[sid] = stat, fingerprint
                if not batch:
                    await asyncio.sleep(0)
                    continue
                # The first query supplies the preceding cumulative baseline once, not per month.
                start = month_start - (
                    timedelta(hours=1) if month_start == ctx.period.start else timedelta()
                )
                while start < month_end:
                    end = min(start + timedelta(days=CHUNK_DAYS), month_end)
                    await async_recorder(self.hass, self._reduce, ctx, batch, start, end)
                    await async_pace()
                    start = end
                for sid, stat in batch.items():
                    data = encode(stat)
                    saved[sid] = {"input": inputs[sid], "output": digest(data), "data": data}
                if cacheable:
                    await cacheable.put(self.id, month, saved)
            if self.checkpoints and self.checkpoints.failed:
                ctx.inputs.unavailable["S1.checkpoints"] = (
                    "Some computation checkpoints are unavailable; remaining statistics "
                    "were read from recorder."
                )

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
        timezone = ctx.period.zone
        for sid, values in rows.items():
            stat = batch[sid]
            for row in values:
                work_checkpoint()
                stamp = dt_util.utc_from_timestamp(float(row["start"]))
                summed = _number(row.get("sum"))
                if stamp < ctx.period.start:
                    stat.previous_sum, stat.sum_at = summed, stamp
                    continue
                if stamp >= ctx.period.end or not any(
                    _number(row.get(key)) is not None for key in ("sum", "mean", "min", "max")
                ):
                    continue
                if stat.kind in CUMULATIVE and stat.previous_sum is None:
                    # A single cumulative reading is a baseline, not measured consumption.
                    stat.previous_sum, stat.sum_at = summed, stamp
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
                        if stat.sum_at == stamp - timedelta(hours=1) and (
                            stat.floor is None or delta < stat.floor
                        ):
                            stat.floor, stat.floor_at = delta, stamp
                    stat.previous_sum, stat.sum_at = summed, stamp
                low, high = _number(row.get("min")), _number(row.get("max"))
                if low is not None and (stat.minimum is None or low < stat.minimum):
                    stat.minimum, stat.minimum_at = low, stamp
                if high is not None and (stat.maximum is None or high > stat.maximum):
                    stat.maximum, stat.maximum_at = high, stamp
                mean = _number(row.get("mean"))
                if mean is not None:
                    outdoor = ctx.inputs.temperature_places.get(sid) == "outdoor"
                    _reduce_mean(stat, mean, stamp, timezone, outdoor=outdoor)
