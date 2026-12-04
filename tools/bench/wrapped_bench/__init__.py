"""In-Core benchmark for HA Wrapped (M0 #5, #33). Throwaway instances only.

`wrapped_bench.run` (mode: idle | aggregate | history | wrapped) counts a year of state
changes one way while sampling, every 10 ms / 500 ms / 1 s:
- event-loop lag (how late a 10 ms sleep wakes up; > 50 ms is a §9 budget breach),
- process RSS (peak minus the starting value),
- recorder commit delay (time for a probe state write to be committed).
The result is returned and written to /config/bench/<mode>-<time>.json.
"""

from __future__ import annotations

import asyncio
import gc
from datetime import timedelta
import json
import logging
from pathlib import Path
import sys
import threading
import time
import traceback
from typing import Any

from homeassistant.components.recorder import get_instance, history
from homeassistant.components.recorder.util import session_scope
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped._compat import vol

DOMAIN = "wrapped_bench"
DAYS = 365
PAUSE = 0.01
HISTORY_WINDOW = timedelta(days=30)


def _rss_mb() -> float:
    with open("/proc/self/status", encoding="ascii") as status:
        for line in status:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    return 0.0


class Sampler:
    """Background probes for loop lag, memory and recorder commit delay."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.lags: list[float] = []
        self.commits: list[float] = []
        self.rss_start = _rss_mb()
        self.rss_peak = self.rss_start
        self._tasks: list[asyncio.Task[None]] = []
        self._running = True

    def start(self) -> None:
        for coro in (self._loop(), self._memory(), self._commits()):
            self._tasks.append(self.hass.async_create_background_task(coro, DOMAIN))

    async def _loop(self) -> None:
        loop = asyncio.get_running_loop()
        while self._running:
            before = loop.time()
            await asyncio.sleep(0.01)
            self.lags.append(loop.time() - before - 0.01)

    async def _memory(self) -> None:
        while self._running:
            self.rss_peak = max(self.rss_peak, _rss_mb())
            await asyncio.sleep(0.5)

    async def _commits(self) -> None:
        recorder = get_instance(self.hass)
        count = 0
        while self._running:
            count += 1
            self.hass.states.async_set("sensor.wrapped_bench_probe", str(count))
            before = time.monotonic()
            await recorder.async_block_till_done()
            self.commits.append(time.monotonic() - before)
            await asyncio.sleep(1)

    async def stop(self) -> dict[str, Any]:
        self._running = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        lags = sorted(self.lags)
        commits = sorted(self.commits)
        return {
            "loop_lag_ms": {
                "samples": len(lags),
                "p50": round(lags[len(lags) // 2] * 1000, 1) if lags else None,
                "p99": round(lags[int(len(lags) * 0.99)] * 1000, 1) if lags else None,
                "max": round(lags[-1] * 1000, 1) if lags else None,
                "over_50ms": sum(lag > 0.05 for lag in lags),
            },
            "commit_delay_s": {
                "samples": len(commits),
                "p50": round(commits[len(commits) // 2], 3) if commits else None,
                "max": round(commits[-1], 3) if commits else None,
                "over_1s": sum(delay > 1 for delay in commits),
            },
            "rss_mb": {
                "start": round(self.rss_start),
                "peak": round(self.rss_peak),
                "increase": round(self.rss_peak - self.rss_start),
            },
        }


async def _aggregate(hass: HomeAssistant, start: float, end: float) -> dict[str, Any]:
    """One GROUP BY per day on the recorder's read-only session, paced between days."""
    from sqlalchemy import text  # noqa: PLC0415

    recorder = get_instance(hass)
    query = text(
        "SELECT metadata_id, COUNT(*) FROM states WHERE last_updated_ts >= :a "
        "AND last_updated_ts < :b GROUP BY metadata_id"
    )
    counts: dict[int, int] = {}
    slowest = 0.0

    def day(a: float, b: float) -> list[tuple[int, int]]:
        with session_scope(hass=hass, read_only=True) as session:
            return [(row[0], row[1]) for row in session.execute(query, {"a": a, "b": b})]

    cursor = start
    while cursor < end:
        before = time.monotonic()
        rows = await recorder.async_add_executor_job(day, cursor, min(cursor + 86400, end))
        slowest = max(slowest, time.monotonic() - before)
        for metadata_id, count in rows:
            counts[metadata_id] = counts.get(metadata_id, 0) + count
        cursor += 86400
        await asyncio.sleep(PAUSE)
    return {"entities": len(counts), "changes": sum(counts.values()), "slowest_day_s": slowest}


async def _history(hass: HomeAssistant, start: float, end: float, limit: float) -> dict[str, Any]:
    """state_changes_during_period per entity per 30-day window; stops after `limit` seconds."""
    from sqlalchemy import text  # noqa: PLC0415

    recorder = get_instance(hass)

    def entity_ids() -> list[str]:
        with session_scope(hass=hass, read_only=True) as session:
            return [row[0] for row in session.execute(text("SELECT entity_id FROM states_meta"))]

    ids = await recorder.async_add_executor_job(entity_ids)
    began = time.monotonic()
    changes = done = 0
    first = dt_util.utc_from_timestamp(start)
    last = dt_util.utc_from_timestamp(end)
    for entity_id in ids:
        window = first
        while window < last:
            stop = min(window + HISTORY_WINDOW, last)
            result = await recorder.async_add_executor_job(
                lambda w=window, s=stop, e=entity_id: history.state_changes_during_period(
                    hass, w, s, e, no_attributes=True, include_start_time_state=False
                )
            )
            changes += sum(len(states) for states in result.values())
            window = stop
            await asyncio.sleep(PAUSE)
        done += 1
        if time.monotonic() - began > limit:
            break
    elapsed = time.monotonic() - began
    return {
        "entities_done": done,
        "entities_total": len(ids),
        "changes": changes,
        "projected_full_s": round(elapsed * len(ids) / max(done, 1)),
    }


async def _wrapped(hass: HomeAssistant, start: float, end: float) -> dict[str, Any]:
    """Generate a real Home Wrapped for the seeded year through the integration's job lane."""
    from custom_components.ha_wrapped.helpers import async_resolve_key, loaded_entry  # noqa: PLC0415

    entry = loaded_entry(hass)
    if entry is None:
        raise vol.Invalid("HA Wrapped is not loaded")
    owner = await hass.auth.async_get_owner()
    if owner is None:
        raise vol.Invalid("No owner user")
    begin = dt_util.as_local(dt_util.utc_from_timestamp(start)).date() + timedelta(days=1)
    finish = dt_util.as_local(dt_util.utc_from_timestamp(end)).date()
    key = await async_resolve_key(
        hass, "home", None, None, owner.id, start=begin.isoformat(), end=finish.isoformat()
    )
    job = entry.runtime_data.jobs.async_start(key, actor_id=owner.id)
    while job.finished is None:
        await asyncio.sleep(1)
    recap = await entry.runtime_data.jobs.async_get_recap(key)
    return {
        "state": str(job.state),
        "period": [begin.isoformat(), finish.isoformat()],
        "work_units": job.work_units,
        "cards": len(recap.cards) if recap else 0,
        "insights": sorted(
            {
                str(card.get("insight_id"))
                for card in (recap.cards if recap else ())
                if "fact" in card
            }
        ),
        "unavailable": recap.unavailable if recap else {},
    }


class SlowCallbacks(logging.Handler):
    """Collect asyncio debug-mode reports of callbacks that held the loop too long."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if "took" in message:
            # Keep the head (which task) and the tail (how long).
            self.records.append(f"{message[:200]} ... {message[-40:]}")


class StallWatch:
    """Watchdog thread that snapshots the loop thread's stack during a stall.

    A heartbeat on the loop every 10 ms; when it is older than the threshold the
    watchdog records where the loop thread is, once per stall.
    """

    def __init__(self, loop: asyncio.AbstractEventLoop, threshold: float = 0.05) -> None:
        self.loop = loop
        self.threshold = threshold
        self.loop_thread = threading.get_ident()
        self.beat = time.monotonic()
        self.stacks: dict[str, int] = {}
        self.gc_pauses: list[tuple[int, float]] = []
        self._running = True
        self._handle: asyncio.TimerHandle | None = None
        self._thread = threading.Thread(target=self._watch, daemon=True)

    def start(self) -> None:
        self._tick()
        self._thread.start()
        gc.callbacks.append(self._gc)

    def _gc(self, phase: str, info: dict[str, int]) -> None:
        """Time every collection; a long one pauses every thread, the loop included."""
        if phase == "start":
            self._gc_began = time.perf_counter()
            return
        took = time.perf_counter() - getattr(self, "_gc_began", time.perf_counter())
        self.gc_pauses.append((info.get("generation", -1), took))

    def _tick(self) -> None:
        self.beat = time.monotonic()
        if self._running:
            self._handle = self.loop.call_later(0.01, self._tick)

    def _watch(self) -> None:
        seen = 0.0
        while self._running:
            time.sleep(0.005)
            beat = self.beat
            if time.monotonic() - beat > self.threshold and beat != seen:
                seen = beat
                frame = sys._current_frames().get(self.loop_thread)  # noqa: SLF001
                if frame is None:
                    continue
                lines = [
                    f"{'/'.join(entry.filename.rsplit('/', 2)[-2:])}:{entry.lineno} {entry.name}"
                    for entry in traceback.extract_stack(frame)
                ]
                key = " <- ".join(reversed(lines[-8:]))
                self.stacks[key] = self.stacks.get(key, 0) + 1
                # An idle loop thread (in select) means another thread holds the
                # GIL: record what every other busy thread is doing.
                for ident, other in sys._current_frames().items():  # noqa: SLF001
                    if ident in {self.loop_thread, threading.get_ident()}:
                        continue
                    entries = traceback.extract_stack(other)
                    if entries and entries[-1].name in {"wait", "_worker", "select", "get"}:
                        continue
                    inner = [
                        f"{'/'.join(entry.filename.rsplit('/', 2)[-2:])}:{entry.lineno} {entry.name}"
                        for entry in entries[-6:]
                    ]
                    other_key = "OTHER " + " <- ".join(reversed(inner))
                    self.stacks[other_key] = self.stacks.get(other_key, 0) + 1

    def stop(self) -> list[dict[str, Any]]:
        self._running = False
        if self._handle:
            self._handle.cancel()
        self._thread.join(1)
        if self._gc in gc.callbacks:
            gc.callbacks.remove(self._gc)
        ranked = sorted(self.stacks.items(), key=lambda item: -item[1])
        slow = sorted((took for _, took in self.gc_pauses), reverse=True)
        gc_report = {
            "collections": len(self.gc_pauses),
            "by_generation": {
                str(gen): sum(1 for g, _ in self.gc_pauses if g == gen) for gen in (0, 1, 2)
            },
            "slowest_ms": [round(took * 1000, 1) for took in slow[:5]],
            "over_50ms": sum(took > 0.05 for took in slow),
        }
        return [{"gc": gc_report}, *({"count": c, "stack": k} for k, c in ranked[:25])]


async def _register(hass: HomeAssistant) -> dict[str, Any]:
    """Give every seeded bench entity a registry entry, as real entities have."""
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415
    from sqlalchemy import text  # noqa: PLC0415

    recorder = get_instance(hass)

    def entity_ids() -> list[str]:
        with session_scope(hass=hass, read_only=True) as session:
            return [
                row[0]
                for row in session.execute(
                    text("SELECT entity_id FROM states_meta WHERE entity_id LIKE '%.bench_%'")
                )
            ]

    registry = er.async_get(hass)
    created = 0
    for entity_id in await recorder.async_add_executor_job(entity_ids):
        domain, _, object_id = entity_id.partition(".")
        if registry.async_get(entity_id) is None:
            registry.async_get_or_create(domain, DOMAIN, entity_id, suggested_object_id=object_id)
            created += 1
    return {"registered": created}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the benchmark action."""

    async def run(call: ServiceCall) -> dict[str, Any]:
        mode = call.data["mode"]
        end = dt_util.utcnow().timestamp()
        start = end - DAYS * 86400
        await asyncio.sleep(2)
        sampler = Sampler(hass)
        sampler.start()
        await asyncio.sleep(5)  # baseline samples before the work starts
        began = time.monotonic()
        trace = SlowCallbacks()
        loop = asyncio.get_running_loop()
        watch = StallWatch(asyncio.get_running_loop())
        if call.data["trace"]:
            watch.start()
            logging.getLogger("asyncio").addHandler(trace)
            loop.slow_callback_duration = 0.05
            loop.set_debug(True)
        if mode == "register":
            result = await _register(hass)
        elif mode == "idle":
            await asyncio.sleep(call.data["limit"])
            result: dict[str, Any] = {"idle_s": call.data["limit"]}
        elif mode == "aggregate":
            result = await _aggregate(hass, start, end)
        elif mode == "history":
            result = await _history(hass, start, end, call.data["limit"])
        else:
            result = await _wrapped(hass, start, end)
        wall = time.monotonic() - began
        if call.data["trace"]:
            loop.set_debug(False)
            logging.getLogger("asyncio").removeHandler(trace)
            result["slow_callbacks"] = trace.records[:40]
            result["stall_stacks"] = watch.stop()
        report = {
            "mode": mode,
            "wall_s": round(wall, 1),
            **result,
            **(await sampler.stop()),
            "ha": hass.config.as_dict()["version"],
        }
        path = Path(hass.config.path("bench", f"{mode}-{int(end)}.json"))
        await hass.async_add_executor_job(
            path.write_text, json.dumps(report, indent=1, default=str)
        )
        return report

    hass.services.async_register(
        DOMAIN,
        "run",
        run,
        schema=vol.Schema(
            {
                vol.Required("mode"): vol.In(
                    ["register", "idle", "aggregate", "history", "wrapped"]
                ),
                vol.Optional("limit", default=900): vol.Coerce(float),
                vol.Optional("trace", default=False): bool,
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    return True
