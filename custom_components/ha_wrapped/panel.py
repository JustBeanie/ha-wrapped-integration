"""Serve the JS bundle and register the sidebar panel and the card."""

from __future__ import annotations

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


def _bundle_hash() -> str:
    """Hash the bundle so browsers fetch a new one after every update."""
    return hashlib.sha256((FRONTEND_DIR / BUNDLE_FILE).read_bytes()).hexdigest()[:12]


async def async_register_static(hass: HomeAssistant) -> str:
    """Serve the frontend folder once per run and return the bundle URL."""
    if not hass.data.get(DATA_STATIC_REGISTERED):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=True)]
        )
        hass.data[DATA_STATIC_REGISTERED] = True
    digest = await hass.async_add_executor_job(_bundle_hash)
    return f"{STATIC_URL}/{BUNDLE_FILE}?v={digest}"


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
