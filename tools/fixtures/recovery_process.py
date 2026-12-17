"""Verify checkpoint recovery in three real Core processes using synthetic data.

Run in a Linux/WSL virtual environment with the CI Home Assistant version. Core
installs its own pinned component requirements. Native prerequisites: g++, ffmpeg
and the TurboJPEG runtime. No existing HA configuration or database is accepted.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime
import hashlib
import json
import logging
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
from threading import Event
from typing import Any
from unittest.mock import patch

from homeassistant import bootstrap, loader
from homeassistant.components.recorder import get_instance
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, RESTART_EXIT_CODE, __version__
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from sqlalchemy import create_engine

from custom_components.ha_wrapped.const import CONF_AUTO_GENERATE, CONF_ROLLUPS, DOMAIN
from custom_components.ha_wrapped.models import JobState, Recap, RecapKey
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from custom_components.ha_wrapped.work import work_checkpoint

from .generate import Base, seed_database

KEY = RecapKey("home", 2025)
FEBRUARY = datetime(2025, 2, 1, tzinfo=UTC)
BASELINE = datetime(2024, 12, 31, 23, tzinfo=UTC).isoformat()
FIXTURE_MARKER = "ha-wrapped-process-recovery-v1\n"
PHASE_TIMEOUT = 180
FIXTURE_SCHEMA = 53
INITIAL_VERSION = 1
REGENERATED_VERSION = INITIAL_VERSION + 1
PHASES = ("interrupt", "resume", "verify")
FIXTURE_DAYS = 60
EXPECTED_GRID_TOTAL = FIXTURE_DAYS * 24


def require(condition: object, message: str) -> None:
    """Keep verification active even when Python runs with optimization enabled."""
    if not condition:
        raise RuntimeError(message)


def fingerprint(value: object) -> str:
    """Compare immutable synthetic publications across processes."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def seed(config: Path) -> None:
    """Create historical statistics before Core opens this new fixture database."""
    database = config / "recorder.db"
    require(not database.exists(), "Refusing to seed an existing database")
    engine = create_engine(f"sqlite:///{database}")
    try:
        Base.metadata.create_all(engine)
        seed_database(engine, days=FIXTURE_DAYS)
    finally:
        engine.dispose()


def available_port() -> int:
    """Avoid the user's HA listener and parallel fixtures."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


async def setup(hass: HomeAssistant, config: Path, phase: str) -> None:
    """Use real Core bootstrap, its saved config entries and the normal config flow."""
    require(
        await asyncio.to_thread((config / ".recovery-fixture").read_text) == FIXTURE_MARKER,
        "Not a fixture",
    )
    if phase == "interrupt":
        await asyncio.to_thread(seed, config)
    loader.async_setup(hass)
    configuration = {
        "homeassistant": {
            "name": "Synthetic recovery fixture",
            "time_zone": "UTC",
            "country": "US",
            "latitude": 0,
            "longitude": 0,
            "unit_system": "metric",
        },
        "recorder": {"db_url": f"sqlite:///{config / 'recorder.db'}", "auto_purge": False},
        "http": {"server_host": "127.0.0.1", "server_port": available_port()},
    }
    require(
        await bootstrap.async_from_config_dict(configuration, hass) is hass, "Core setup failed"
    )
    if phase == "interrupt":
        flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        require(flow["type"] == "form", "Config flow did not offer setup")
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
        require(result["type"] == "create_entry", "Config flow did not create the integration")
    await hass.async_block_till_done()
    entries = hass.config_entries.async_entries(DOMAIN)
    require(len(entries) == 1 and entries[0].state is ConfigEntryState.LOADED, "Entry did not load")
    entry = entries[0]
    if phase == "interrupt":
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_ROLLUPS: False, CONF_AUTO_GENERATE: False}
        )
        await hass.async_block_till_done()
    require(not entry.options[CONF_ROLLUPS], "Fixture collection must stay disabled")
    require(not entry.options[CONF_AUTO_GENERATE], "Seasonal generation must stay disabled")
    require(get_instance(hass).schema_version == FIXTURE_SCHEMA, "Unexpected recorder schema")


async def start(hass: HomeAssistant) -> asyncio.Task[int]:
    """Run the actual Core lifecycle without taking over the parent process's signals."""
    started = asyncio.Event()

    @callback
    def ready(_event: object) -> None:
        started.set()

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, ready)
    task = asyncio.create_task(hass.async_run(attach_signals=False))
    await asyncio.wait_for(started.wait(), 60)
    await hass.async_block_till_done()
    await get_instance(hass).async_block_till_done()
    return task


async def history(hass: HomeAssistant, entry_id: str) -> list[dict[str, Any]]:
    """Read the integration's own versioned file through HA Store, without editing it."""
    return (
        await Store[list[dict[str, Any]]](hass, 1, f"{DOMAIN}/{entry_id}/2025.recaps").async_load()
        or []
    )


async def generate(hass: HomeAssistant) -> None:
    """Start generation through the production action as an authorized automation."""
    await hass.services.async_call(
        DOMAIN, "generate", {"scope": "home", "year": 2025}, blocking=True
    )


def grid_total(recap: Recap) -> float:
    """Check the known fixture meter's unit as well as its arithmetic."""
    for card in recap.cards:
        fact = card.get("fact", {})
        if fact.get("subject") == "sensor.grid":
            require(fact["unit"] == "kWh", "Unexpected fixture energy unit")
            return float(fact["value"])
    raise RuntimeError("The fixture grid insight is missing")


async def phase(config: Path, selected: str) -> dict[str, Any]:  # noqa: PLR0915
    """Exercise one linked lifecycle phase; only the recorder-chunk barrier is instrumented."""
    calls: list[str] = []
    entered = Event()
    runtime: dict[str, Any] = {}
    reduce = StatisticsProvider._reduce  # noqa: SLF001 -- trace real reads; no provider/data mocks

    def trace(self, context, batch, first, last):
        if selected == "interrupt" and first >= FEBRUARY:
            entered.set()
            job = runtime["jobs"].running
            require(job is not None, "No active job at the chunk barrier")
            require(job.signal.wait(30), "Core did not request cancellation during restart")
            work_checkpoint()
        calls.append(first.isoformat())
        reduce(self, context, batch, first, last)

    hass = HomeAssistant(str(config))
    run: asyncio.Task[int] | None = None
    with patch.object(StatisticsProvider, "_reduce", trace):
        try:
            await setup(hass, config, selected)
            entry = hass.config_entries.async_entries(DOMAIN)[0]
            jobs = runtime["jobs"] = entry.runtime_data.jobs
            pending = await jobs.recovery_storage.load()
            require(not jobs.jobs, "Generation ran before Core startup")
            if selected == "resume":
                require(
                    pending is not None and pending.key == KEY.as_dict(), "Request was not saved"
                )
            else:
                require(pending is None, "Unexpected pending request")
            run = await start(hass)
            result: dict[str, Any] = {
                "phase": selected,
                "pid": os.getpid(),
                "ha_version": __version__,
                "entry_id": entry.entry_id,
            }
            if selected == "interrupt":
                await generate(hass)
                require(await asyncio.to_thread(entered.wait, 45), "No February chunk was reached")
                job = jobs.running
                saved = await jobs.recovery_storage.load()
                index = await jobs.checkpoint_storage.index.async_load()
                require(
                    index and list(index.values()) == [["S1/2025-01"]], "January was not committed"
                )
                require(
                    job and saved and saved.request_id == job.request_id, "Request identity changed"
                )
                require(saved.version == INITIAL_VERSION, "Wrong initial target version")
                require(
                    not await history(hass, entry.entry_id), "An interrupted recap was published"
                )
                result.update(job_id=job.id, request_id=saved.request_id, cached_month="2025-01")
                await hass.async_stop(RESTART_EXIT_CODE)
                require(await run == RESTART_EXIT_CODE, "Core did not exit for restart")
                require(
                    job.state is JobState.CANCELLED and job.preserve_request, "Restart lost intent"
                )
                result["core_exit_code"] = RESTART_EXIT_CODE
            elif selected == "resume":
                await asyncio.wait_for(jobs.async_wait_stopped(), 60)
                job = jobs.jobs.get(KEY)
                require(
                    job and job.resumed and job.state is JobState.READY,
                    "Core did not recover automatically",
                )
                require(
                    job.request_id == pending.request_id, "Recovery created a different request"
                )
                require(min(calls) == FEBRUARY.isoformat(), "Recovery reread the completed month")
                recap = await jobs.async_get_recap(KEY)
                require(
                    recap and recap.version == INITIAL_VERSION,
                    "Recovery did not publish version one",
                )
                total = grid_total(recap)
                require(total == EXPECTED_GRID_TOTAL, "Recovered arithmetic changed")
                records = await history(hass, entry.entry_id)
                require(len(records) == 1, "Recovery published duplicate versions")
                require(
                    await jobs.recovery_storage.load() is None, "Committed recovery was not cleared"
                )
                result.update(
                    job_id=job.id,
                    request_id=job.request_id,
                    version=recap.version,
                    grid_total=total,
                    version_one=fingerprint(records[0]),
                    event_timestamp=hass.states.get("event.ha_wrapped_recap").state,
                )
            else:
                await asyncio.wait_for(jobs.async_wait_stopped(), 60)
                require(
                    not calls and not jobs.jobs, "A committed recap was generated again on startup"
                )
                records = await history(hass, entry.entry_id)
                require(len(records) == 1, "Saved version count changed on restart")
                result.update(
                    version_one=fingerprint(records[0]),
                    auto_queries=len(calls),
                    event_timestamp=hass.states.get("event.ha_wrapped_recap").state,
                )
                await generate(hass)
                await asyncio.wait_for(jobs.async_wait_stopped(), 60)
                recap = await jobs.async_get_recap(KEY)
                require(
                    recap and recap.version == REGENERATED_VERSION,
                    "Explicit regeneration did not create version two",
                )
                require(min(calls) == BASELINE, "Explicit regeneration reused stale checkpoints")
                require(grid_total(recap) == EXPECTED_GRID_TOTAL, "Fresh arithmetic changed")
                updated = await history(hass, entry.entry_id)
                require(
                    len(updated) == REGENERATED_VERSION
                    and fingerprint(updated[0]) == result["version_one"],
                    "Prior version mutated",
                )
                result["regenerated_version"] = recap.version
                result["regenerated_grid_total"] = grid_total(recap)
            if hass.state is not CoreState.stopped:
                await hass.async_stop()
                require(await run == 0, "Core did not stop normally")
            require(not get_instance(hass).is_alive(), "Recorder thread outlived Core shutdown")
            result["query_starts"] = calls
            return result
        finally:
            if hass.state is not CoreState.stopped:
                await hass.async_stop(force=True)
                if run is not None:
                    await run


def worker(root: Path, selected: str) -> dict[str, Any]:
    """Bound each actual child process and keep its log outside HA's private storage."""
    log = root / "logs" / f"{selected}.log"
    with log.open("w") as output:
        process = subprocess.Popen(  # noqa: S603 -- fixed module, interpreter and new fixture paths
            [
                sys.executable,
                "-m",
                "tools.fixtures.recovery_process",
                "--phase",
                selected,
                "--artifacts",
                str(root),
            ],
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            code = process.wait(timeout=PHASE_TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise RuntimeError(
                f"Core fixture {selected} exceeded its verification deadline"
            ) from None
    text = log.read_text()
    expected_exit = RESTART_EXIT_CODE if selected == "interrupt" else 0
    require(code == expected_exit, f"Core fixture {selected} failed:\n{text[-5000:]}")
    require(
        "ERROR:" not in text and "Timed out waiting" not in text,
        f"Core lifecycle errors:\n{text[-5000:]}",
    )
    require(
        "Detected that custom integration" not in text, "Deprecated custom integration API was used"
    )
    return json.loads((root / "reports" / f"{selected}.json").read_text())


def main() -> None:
    """Keep real configurations out of this self-contained three-process verifier."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--phase", choices=PHASES)
    args = parser.parse_args()
    require(sys.platform == "linux", "Run this fixture in Linux or WSL")
    if args.phase:
        require(args.artifacts is not None, "Worker needs its fixture directory")
        root = args.artifacts.resolve()
        require(
            (root / "config" / ".recovery-fixture").read_text() == FIXTURE_MARKER, "Not a fixture"
        )
        result = asyncio.run(phase(root / "config", args.phase))
        (root / "reports" / f"{args.phase}.json").write_text(json.dumps(result, indent=2) + "\n")
        raise SystemExit(result.get("core_exit_code", 0))
    if args.artifacts is None:
        root = Path(tempfile.mkdtemp(prefix="ha-wrapped-recovery-"))
    else:
        root = args.artifacts.resolve()
        require(
            not root.exists(), "Choose a new artifact directory; existing paths are never reused"
        )
        root.mkdir(parents=True)
    config = root / "config"
    (config / "custom_components").mkdir(parents=True)
    (config / ".recovery-fixture").write_text(FIXTURE_MARKER)
    (config / "custom_components" / DOMAIN).symlink_to(
        Path(__file__).resolve().parents[2] / "custom_components" / DOMAIN, target_is_directory=True
    )
    (root / "reports").mkdir()
    (root / "logs").mkdir()
    print(f"Synthetic fixture artifacts: {root}", flush=True)  # noqa: T201
    interrupted, resumed, verified = (worker(root, selected) for selected in PHASES)
    require(
        len({item["pid"] for item in (interrupted, resumed, verified)}) == len(PHASES),
        "Workers reused a process",
    )
    require(
        interrupted["entry_id"] == resumed["entry_id"] == verified["entry_id"],
        "Core did not restore its config entry",
    )
    require(
        interrupted["request_id"] == resumed["request_id"], "Request did not survive process exit"
    )
    require(interrupted["job_id"] != resumed["job_id"], "Recovered attempt did not get a fresh ID")
    require(
        resumed["version_one"] == verified["version_one"],
        "Published version changed across restart",
    )
    require(
        resumed["grid_total"] == verified["regenerated_grid_total"],
        "Cached and fresh totals differ",
    )
    require(
        resumed["event_timestamp"] == verified["event_timestamp"],
        "Startup replayed the ready event",
    )
    summary = {
        "ha_version": __version__,
        "processes": len(PHASES),
        "grid_total": resumed["grid_total"],
        "regenerated_grid_total": verified["regenerated_grid_total"],
        "grid_unit": "kWh",
        "cached_month": interrupted["cached_month"],
        "first_resumed_query": min(resumed["query_starts"]),
        "automatic_version": resumed["version"],
        "regenerated_version": verified["regenerated_version"],
        "duplicate_startup_queries": verified["auto_queries"],
        "artifacts": str(root),
    }
    (root / "reports" / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))  # noqa: T201 -- standalone fixture result, synthetic data only


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    main()
