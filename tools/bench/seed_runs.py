"""Add cleanly closed weekly recorder runs over the seeded year (HA stopped).

Activity counting only trusts time inside verified recording sessions, so a seeded year needs
the run history a real instance would have: weekly restarts, each run closed correctly.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import sqlite3

DB = "/config/home-assistant_v2.db"

conn = sqlite3.connect(DB)
(first,) = conn.execute("SELECT MIN(start) FROM recorder_runs").fetchone()
# SQLite stores recorder datetimes as naive UTC text.
stop = datetime.fromisoformat(first).replace(tzinfo=None) - timedelta(minutes=5)
cursor = stop - timedelta(days=366)
rows = []
while cursor < stop:
    end = min(cursor + timedelta(days=7), stop)
    closed = end - timedelta(minutes=2)
    rows.append((cursor.isoformat(" "), closed.isoformat(" "), 0, cursor.isoformat(" ")))
    cursor = end
conn.executemany(
    "INSERT INTO recorder_runs (start, end, closed_incorrect, created) VALUES (?,?,?,?)", rows
)
conn.commit()
print(f"added {len(rows)} runs before {stop.isoformat()}")
