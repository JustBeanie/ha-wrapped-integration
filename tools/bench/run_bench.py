"""Run one wrapped_bench mode through the WebSocket API and print the report.

docker exec ha-wrapped-dev python /config/bench/run_bench.py aggregate|history|wrapped [limit]
"""

from __future__ import annotations

import asyncio
import json
import sys

import aiohttp

sys.path.insert(0, "/config/bench")
from haws import Client


async def main() -> None:
    data: dict[str, object] = {"mode": sys.argv[1]}
    for arg in sys.argv[2:]:
        if arg == "trace":
            data["trace"] = True
        else:
            data["limit"] = float(arg)
    async with aiohttp.ClientSession() as session:
        client = await Client.connect(session)
        result = await client.call(
            "call_service",
            domain="wrapped_bench",
            service="run",
            service_data=data,
            return_response=True,
        )
    print(json.dumps(result["response"], indent=1))


asyncio.run(main())
