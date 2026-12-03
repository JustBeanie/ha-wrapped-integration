"""Build synthetic schema-53 statistics databases for engine tests and profiling."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import random
from typing import Any

from homeassistant.components.recorder.db_schema import (
    Base,
    SchemaChanges,
    Statistics,
    StatisticsMeta,
)
from sqlalchemy import Engine, create_engine

MAX_DAYS = 366
INSERT_BATCH = 1000
BATTERY_CHANGE_HOUR = 12
ENERGY_RATES = (1.0, 2.0, 0.5, 100.0, 0.05)

SIZES = {"small": 12, "medium": 100, "large": 1000}
METERS = (
    ("sensor.grid", "kWh", "energy"),
    ("sensor.solar", "kWh", "energy"),
    ("sensor.export", "kWh", "energy"),
    ("sensor.device", "Wh", "energy"),
    ("sensor.other_device", "kWh", "energy"),
    ("sensor.temperature", "°C", "temperature"),
    ("sensor.outdoor_temperature", "°F", "temperature"),
    ("sensor.humidity", "%", "humidity"),
    ("sensor.co2", "ppm", "co2"),
    ("sensor.battery", "%", "battery"),
)


def seed_database(
    engine: Engine,
    *,
    size: str = "small",
    seed: int = 42,
    year: int = 2025,
    days: int = 365,
) -> dict[str, Any]:
    """Insert bounded batches into a new or empty recorder statistics database."""
    if size not in SIZES or not 1 <= days <= MAX_DAYS:
        raise ValueError("Use a supported size and 1 to 366 days")
    rng = random.Random(seed)  # noqa: S311 -- reproducible synthetic fixtures, no secrets
    start = datetime(year, 1, 1, tzinfo=UTC)
    count = SIZES[size]
    with engine.begin() as conn:
        if conn.execute(SchemaChanges.__table__.select()).first() is None:
            conn.execute(SchemaChanges.__table__.insert(), {"schema_version": 53, "changed": start})
        for index in range(count):
            sid, unit, kind = (
                METERS[index]
                if index < len(METERS)
                else (f"sensor.fixture_energy_{index:04}", "kWh", "energy")
            )
            metadata: dict[str, Any] = {
                "id": index + 1,
                "statistic_id": sid,
                "source": "recorder",
                "name": sid,
                "unit_of_measurement": unit,
                "has_sum": kind == "energy",
                "has_mean": kind != "energy",
            }
            if "mean_type" in StatisticsMeta.__table__.columns:
                metadata["mean_type"] = int(kind != "energy")
            conn.execute(StatisticsMeta.__table__.insert(), metadata)
            rows = []
            summed = 1000.0
            for hour in range(-1, days * 24):
                stamp = start + timedelta(hours=hour)
                value = 20.0 + rng.random() * 5
                if kind == "energy":
                    rate = ENERGY_RATES[index] if index < len(ENERGY_RATES) else 0.1
                    summed += rate
                elif kind == "humidity":
                    value = 40.0 + rng.random() * 20
                elif kind == "co2":
                    value = 500.0 + rng.random() * 400
                elif kind == "battery":
                    value = 20.0 if hour < BATTERY_CHANGE_HOUR else 95.0
                elif unit == "°F":
                    value = 32 + value * 9 / 5
                rows.append(
                    {
                        "metadata_id": index + 1,
                        "start_ts": stamp.timestamp(),
                        "created_ts": stamp.timestamp() + 3600,
                        "sum": summed if kind == "energy" else None,
                        "state": summed if kind == "energy" else None,
                        "mean": value if kind != "energy" else None,
                        "min": value - 1 if kind != "energy" else None,
                        "max": value + 1 if kind != "energy" else None,
                    }
                )
                if len(rows) == INSERT_BATCH:
                    conn.execute(Statistics.__table__.insert(), rows)
                    rows = []
            if rows:
                conn.execute(Statistics.__table__.insert(), rows)
    return {
        "schema": 53,
        "size": size,
        "seed": seed,
        "year": year,
        "days": days,
        "statistic_ids": count,
        "rows": count * (days * 24 + 1),
    }


def main() -> None:
    """Create a standalone fixture; refuse to overwrite an existing database."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--size", choices=SIZES, default="small")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--days", type=int, default=365)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; choose a new path")
    engine = create_engine(f"sqlite:///{args.output}")
    Base.metadata.create_all(engine)
    try:
        manifest = seed_database(
            engine, size=args.size, seed=args.seed, year=args.year, days=args.days
        )
    finally:
        engine.dispose()
    args.output.with_suffix(".json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
