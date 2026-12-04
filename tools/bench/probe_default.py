"""M0 #1/#2 on a fresh default install: statistics, recorded event types, Assist, logbook.

Run inside the HA container: python /config/bench/probe_default.py > /config/bench/default.json
"""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import UTC, datetime, timedelta
import json
import sqlite3
import sys

import aiohttp

sys.path.insert(0, "/config/bench")
from haws import Client

DB = "/config/home-assistant_v2.db"


def event_counts() -> dict[str, dict[str, int]]:
    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as conn:
        rows = conn.execute(
            "SELECT t.event_type, COUNT(*), SUM(e.context_user_id_bin IS NOT NULL) "
            "FROM events e JOIN event_types t ON e.event_type_id = t.event_type_id "
            "GROUP BY t.event_type ORDER BY 2 DESC"
        ).fetchall()
    return {name: {"rows": count, "with_user": int(users or 0)} for name, count, users in rows}


def table_counts() -> dict[str, int]:
    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as conn:
        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608
            for table in (
                "states",
                "states_meta",
                "events",
                "statistics",
                "statistics_meta",
                "statistics_short_term",
            )
        }


async def main() -> None:
    report: dict[str, object] = {"probed": datetime.now(UTC).isoformat()}
    async with aiohttp.ClientSession() as session:
        client = await Client.connect(session)
        config = await client.call("get_config")
        report["version"] = config["version"]
        report["components"] = len(config["components"])
        ids = await client.call("recorder/list_statistic_ids")
        report["statistic_ids"] = {
            "total": len(ids),
            "by_kind": Counter(
                "sum"
                if item.get("has_sum")
                else "mean"
                if item.get("has_mean") or item.get("mean_type")
                else "other"
                for item in ids
            ),
            "by_unit": Counter(item.get("statistics_unit_of_measurement") or "" for item in ids),
            "ids": sorted(item["statistic_id"] for item in ids),
        }
        report["events_before"] = event_counts()
        # An action and an Assist request, both from a signed-in user.
        await client.call(
            "call_service",
            domain="persistent_notification",
            service="create",
            service_data={"message": "M0 probe", "notification_id": "m0_probe"},
        )
        assist = await client.call("conversation/process", text="what time is it", language="en")
        report["assist_response_type"] = assist["response"]["response_type"]
        await client.call(
            "call_service",
            domain="persistent_notification",
            service="dismiss",
            service_data={"notification_id": "m0_probe"},
        )
        await asyncio.sleep(8)  # past the recorder's 5 s commit interval
        report["events_after"] = event_counts()
        report["tables"] = table_counts()
        now = datetime.now(UTC)
        logbook = await client.call(
            "logbook/get_events",
            start_time=(now - timedelta(days=10)).isoformat(),
            end_time=now.isoformat(),
        )
        report["logbook"] = {
            "entries": len(logbook),
            "by_domain": Counter(item.get("domain") or "" for item in logbook),
            "events": Counter(
                item.get("message", "") if not item.get("entity_id") else "state_change"
                for item in logbook
            ).most_common(15),
        }
    print(json.dumps(report, indent=1, default=str))


asyncio.run(main())
