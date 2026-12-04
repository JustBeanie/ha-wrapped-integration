"""Seed a stopped throwaway HA's SQLite recorder with a year of synthetic history (M0 #5, #33).

About 1,100 entities over the last 365 days: states with user/automation contexts, automation
runs as `automation_triggered` events plus automation state rows, and hourly long-term statistics
for every numeric sensor. Run with Home Assistant stopped, in a container from the same image:

  docker run --rm -v ~/ha-config:/config --entrypoint python IMAGE /config/bench/seed.py
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import random
import sqlite3
import time

DB = "/config/home-assistant_v2.db"
DAYS = 365
BATCH = 50_000
SEED = 42

# domain, count, changes per day, user share, automation share
PLAN = (
    ("sensor", 280, 144, 0.0, 0.0),
    ("binary_sensor", 200, 40, 0.0, 0.0),
    ("light", 250, 10, 0.05, 0.6),
    ("switch", 150, 8, 0.05, 0.6),
    ("media_player", 50, 15, 0.3, 0.1),
    ("person", 4, 6, 0.0, 0.0),
    ("device_tracker", 26, 6, 0.0, 0.0),
)
AUTOMATIONS = 120
RUNS_PER_DAY = 15
ENERGY_SENSORS = 40
USERS = [random.Random(SEED + n).randbytes(16) for n in range(3)]


def values(domain: str, rng: random.Random, index: int) -> list[str]:
    if domain == "sensor":
        return [f"{rng.uniform(10, 30):.1f}"]
    if domain in {"person", "device_tracker"}:
        return ["home", "not_home", "work"]
    if domain == "media_player":
        return ["playing", "paused", "idle", "off"]
    return ["on", "off"]


def main() -> None:
    rng = random.Random(SEED)
    started = time.monotonic()
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA synchronous=OFF")
    end = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=DAYS)
    t0, t1 = start.timestamp(), end.timestamp()

    entities: list[tuple[str, str, int, float, float]] = []
    for domain, count, per_day, user_share, auto_share in PLAN:
        entities += [
            (domain, f"{domain}.bench_{domain}_{n:03d}", per_day, user_share, auto_share)
            for n in range(count)
        ]
    automations = [f"automation.bench_{n:03d}" for n in range(AUTOMATIONS)]
    all_ids = [entity_id for _, entity_id, *_ in entities] + automations

    meta: dict[str, int] = {}
    attrs: dict[str, int] = {}
    for entity_id in all_ids:
        cur = conn.execute("INSERT INTO states_meta (entity_id) VALUES (?)", (entity_id,))
        meta[entity_id] = cur.lastrowid or 0
        shared = json.dumps({"friendly_name": entity_id.split(".", 1)[1].replace("_", " ").title()})
        cur = conn.execute(
            "INSERT INTO state_attributes (hash, shared_attrs) VALUES (?, ?)",
            (hash(shared) & 0xFFFFFFFF, shared),
        )
        attrs[entity_id] = cur.lastrowid or 0
    conn.commit()

    sql = (
        "INSERT INTO states (state, last_updated_ts, metadata_id, attributes_id, origin_idx, "
        "context_id_bin, context_user_id_bin, context_parent_id_bin) VALUES (?,?,?,?,0,?,?,?)"
    )
    rows: list[tuple[object, ...]] = []
    total = 0

    def flush() -> None:
        nonlocal rows, total
        conn.executemany(sql, rows)
        conn.commit()
        total += len(rows)
        rows = []

    for index, (domain, entity_id, per_day, user_share, auto_share) in enumerate(entities):
        choices = values(domain, rng, index)
        n = per_day * DAYS
        for when in sorted(rng.uniform(t0, t1) for _ in range(n)):
            roll = rng.random()
            user = rng.choice(USERS) if roll < user_share else None
            parent = rng.randbytes(16) if user is None and roll < user_share + auto_share else None
            state = (
                f"{float(choices[0]) + rng.uniform(-5, 5):.1f}"
                if domain == "sensor"
                else rng.choice(choices)
            )
            rows.append(
                (state, when, meta[entity_id], attrs[entity_id], rng.randbytes(16), user, parent)
            )
            if len(rows) >= BATCH:
                flush()
    flush()
    print(f"entity states {total:,} in {time.monotonic() - started:.0f}s", flush=True)

    # Automation runs: an event per run plus the automation's state row (last_triggered changes).
    (type_id,) = conn.execute(
        "INSERT INTO event_types (event_type) VALUES ('automation_triggered') "
        "RETURNING event_type_id"
    ).fetchone()
    data_ids = {}
    for entity_id in automations:
        shared = json.dumps({"name": entity_id, "entity_id": entity_id, "source": "state"})
        (data_ids[entity_id],) = conn.execute(
            "INSERT INTO event_data (hash, shared_data) VALUES (?, ?) RETURNING data_id",
            (hash(shared) & 0xFFFFFFFF, shared),
        ).fetchone()
    events = []
    for entity_id in automations:
        for when in sorted(rng.uniform(t0, t1) for _ in range(RUNS_PER_DAY * DAYS)):
            context = rng.randbytes(16)
            events.append((type_id, data_ids[entity_id], when, context))
            rows.append(("on", when, meta[entity_id], attrs[entity_id], context, None, None))
            if len(rows) >= BATCH:
                flush()
    flush()
    for chunk in range(0, len(events), BATCH):
        conn.executemany(
            "INSERT INTO events "
            "(event_type_id, data_id, time_fired_ts, origin_idx, context_id_bin) "
            "VALUES (?,?,?,0,?)",
            events[chunk : chunk + BATCH],
        )
        conn.commit()
    print(f"states {total:,}, automation events {len(events):,}", flush=True)

    # Hourly long-term statistics: energy sums for some sensors, means for the rest.
    sensors = [entity_id for domain, entity_id, *_ in entities if domain == "sensor"]
    stat_rows = 0
    hours = DAYS * 24
    for index, entity_id in enumerate(sensors):
        energy = index < ENERGY_SENSORS
        (meta_id,) = conn.execute(
            "INSERT INTO statistics_meta (statistic_id, source, unit_of_measurement, unit_class, "
            "has_mean, has_sum, name, mean_type) VALUES (?,?,?,?,?,?,NULL,?) RETURNING id",
            (
                entity_id,
                "recorder",
                "kWh" if energy else "°C",
                "energy" if energy else "temperature",
                0 if energy else 1,
                1 if energy else 0,
                0 if energy else 1,
            ),
        ).fetchone()
        total_sum = 0.0
        batch = []
        for hour in range(hours):
            ts = t0 + hour * 3600
            if energy:
                total_sum += rng.uniform(0, 0.4)
                batch.append((meta_id, ts, ts + 3600, None, None, None, total_sum, total_sum))
            else:
                mean = 20 + rng.uniform(-5, 5)
                batch.append((meta_id, ts, ts + 3600, mean, mean - 1, mean + 1, None, None))
        conn.executemany(
            "INSERT INTO statistics "
            "(metadata_id, start_ts, created_ts, mean, min, max, state, sum) "
            "VALUES (?,?,?,?,?,?,?,?)",
            batch,
        )
        stat_rows += len(batch)
        conn.commit()
    print(f"statistics {stat_rows:,} rows for {len(sensors)} ids", flush=True)
    conn.execute("ANALYZE")
    conn.commit()
    conn.close()
    print(f"done in {time.monotonic() - started:.0f}s; entities {len(all_ids)}", flush=True)


if __name__ == "__main__":
    main()
