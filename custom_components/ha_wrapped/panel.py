"""Serve the JS bundle and register the sidebar panel and the card."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import (
    BUNDLE_FILE,
    DOMAIN,
    PANEL_ELEMENT,
    PANEL_ICON,
    PANEL_TITLE,
    PANEL_URL_PATH,
    STATIC_URL,
)

FRONTEND_DIR = Path(__file__).parent / "frontend"
DATA_STATIC_REGISTERED = f"{DOMAIN}_static_registered"
DATA_BUNDLE_URL = f"{DOMAIN}_bundle_url"


def _bundle_hash() -> str:
    """Hash the entry so browsers fetch a new one after every update.

    The entry imports content-hashed chunk files by name, so its hash changes with theirs.
    """
    return hashlib.sha256((FRONTEND_DIR / BUNDLE_FILE).read_bytes()).hexdigest()[:12]


async def async_register_static(hass: HomeAssistant) -> str:
    """Serve the frontend folder and hash the bundle once per run; return the bundle URL."""
    if url := hass.data.get(DATA_BUNDLE_URL):
        return str(url)
    if hass.data.get(DATA_STATIC_REGISTERED):
        digest = await hass.async_add_executor_job(_bundle_hash)
    else:
        # Register the static path while the executor reads and hashes the bundle.
        digest, _ = await asyncio.gather(
            hass.async_add_executor_job(_bundle_hash),
            hass.http.async_register_static_paths(
                [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=True)]
            ),
        )
        hass.data[DATA_STATIC_REGISTERED] = True
    url = f"{STATIC_URL}/{BUNDLE_FILE}?v={digest}"
    hass.data[DATA_BUNDLE_URL] = url
    return url


async def async_register_frontend(hass: HomeAssistant, bundle_url: str) -> None:
    """Add the sidebar panel and load the card on every dashboard."""
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        module_url=bundle_url,
        require_admin=False,
    )
    frontend.add_extra_js_url(hass, bundle_url)


def async_unregister_frontend(hass: HomeAssistant, bundle_url: str) -> None:
    """Remove the panel and the card loader."""
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    frontend.remove_extra_js_url(hass, bundle_url)
