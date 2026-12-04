"""Minimal Home Assistant WebSocket client for the M0 probes; runs inside the HA container.

Reads HA_USER/HA_PASS from the throwaway instance's credentials file (path in HA_CREDS).
"""

from __future__ import annotations

import itertools
import os
from typing import Any

import aiohttp

URL = os.environ.get("HA_URL", "http://localhost:8123")


def _credentials() -> tuple[str, str]:
    values: dict[str, str] = {}
    with open(os.environ.get("HA_CREDS", "/config/.dev-credentials"), encoding="utf-8") as file:
        for line in file:
            key, _, value = line.strip().partition("=")
            values[key] = value
    return values["HA_USER"], values["HA_PASS"]


async def access_token(session: aiohttp.ClientSession) -> str:
    """Log in with the throwaway test account and return a short-lived access token."""
    user, password = _credentials()
    client = f"{URL}/"
    async with session.post(
        f"{URL}/auth/login_flow",
        json={"client_id": client, "handler": ["homeassistant", None], "redirect_uri": client},
    ) as response:
        flow = await response.json()
    async with session.post(
        f"{URL}/auth/login_flow/{flow['flow_id']}",
        json={"client_id": client, "username": user, "password": password},
    ) as response:
        code = (await response.json())["result"]
    async with session.post(
        f"{URL}/auth/token",
        data={"grant_type": "authorization_code", "code": code, "client_id": client},
    ) as response:
        return str((await response.json())["access_token"])


class Client:
    """Authenticated WebSocket connection with request/response calls."""

    def __init__(self, session: aiohttp.ClientSession, ws: aiohttp.ClientWebSocketResponse) -> None:
        self.session = session
        self.ws = ws
        self._ids = itertools.count(1)

    @classmethod
    async def connect(cls, session: aiohttp.ClientSession) -> Client:
        token = await access_token(session)
        ws = await session.ws_connect(f"{URL}/api/websocket", max_msg_size=0)
        await ws.receive_json()
        await ws.send_json({"type": "auth", "access_token": token})
        if (await ws.receive_json())["type"] != "auth_ok":
            raise RuntimeError("auth failed")
        return cls(session, ws)

    async def call(self, msg_type: str, **data: Any) -> Any:
        msg_id = next(self._ids)
        await self.ws.send_json({"id": msg_id, "type": msg_type, **data})
        while True:
            reply = await self.ws.receive_json(timeout=3600)
            if reply.get("id") == msg_id and reply.get("type") == "result":
                if not reply["success"]:
                    raise RuntimeError(f"{msg_type}: {reply['error']}")
                return reply["result"]
