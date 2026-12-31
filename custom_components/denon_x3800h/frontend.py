"""Frontend static asset registration for the bundled Denon AVR-X3800H Lovelace card."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARD_URL_BASE = "/denon_x3800h_static"
CARD_FILENAME = "denon-x3800h-card.js"
CARD_VERSION = "3.3.0"
CARD_STATIC_URL = f"{CARD_URL_BASE}/{CARD_FILENAME}"
CARD_VERSIONED_URL = f"{CARD_STATIC_URL}?v={CARD_VERSION}"

_FRONTEND_DIR = Path(__file__).parent / "frontend"
_REGISTERED_KEY = "frontend_registered"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Register the bundled Lovelace card JS static path and frontend extra module URL."""
    domain_data: dict[str, Any] = hass.data.setdefault(DOMAIN, {})
    if domain_data.get(_REGISTERED_KEY):
        return

    card_path = _FRONTEND_DIR / CARD_FILENAME
    if not card_path.is_file():
        _LOGGER.warning("Bundled Denon X3800H card file missing at %s", card_path)
        return

    http = getattr(hass, "http", None)
    if http is None:
        _LOGGER.debug("Home Assistant HTTP component unavailable; skipping card registration")
        return

    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig
    except ImportError as err:
        _LOGGER.debug("Frontend/HTTP imports unavailable; skipping card registration: %s", err)
        return

    await http.async_register_static_paths(
        [StaticPathConfig(CARD_STATIC_URL, str(card_path), cache_headers=False)]
    )
    add_extra_js_url(hass, CARD_VERSIONED_URL)
    domain_data[_REGISTERED_KEY] = True
    _LOGGER.debug("Registered Denon AVR-X3800H Lovelace card at %s", CARD_VERSIONED_URL)
