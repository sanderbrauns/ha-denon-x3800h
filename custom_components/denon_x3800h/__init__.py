"""The Denon AVR-X3800H Home Assistant integration."""

from __future__ import annotations

from datetime import timedelta
import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DenonX3800HClient, DenonX3800HError
from .const import (
    ATTR_COMMAND,
    ATTR_QUICK_SELECT,
    ATTR_ZONE,
    CONF_HTTP_PORT,
    CONF_SCAN_INTERVAL,
    CONF_SHOW_ALL_SOURCES,
    CONF_TELNET_PORT,
    CONF_USE_HTTPS,
    CONF_USE_TELNET,
    CONF_ZONE2,
    CONF_ZONE3,
    DEFAULT_HTTP_PORT,
    DEFAULT_POLL_INTERVAL_NO_TELNET,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SHOW_ALL_SOURCES,
    DEFAULT_TELNET_PORT,
    DEFAULT_USE_HTTPS,
    DEFAULT_USE_TELNET,
    DEFAULT_ZONE2,
    DEFAULT_ZONE3,
    DOMAIN,
    PLATFORMS,
    SERVICE_SELECT_QUICK_SELECT,
    SERVICE_SEND_COMMAND,
)
from .coordinator import DenonX3800HCoordinator

_LOGGER = logging.getLogger(__name__)

type DenonX3800HConfigEntry = ConfigEntry[DenonX3800HCoordinator]

SERVICE_SEND_COMMAND_SCHEMA = vol.Schema(
    {
        vol.Optional("device_id"): cv.string,
        vol.Required(ATTR_COMMAND): cv.string,
    }
)

SERVICE_QUICK_SELECT_SCHEMA = vol.Schema(
    {
        vol.Optional("device_id"): cv.string,
        vol.Required(ATTR_QUICK_SELECT): vol.All(vol.Coerce(int), vol.Range(min=1, max=4)),
        vol.Optional(ATTR_ZONE, default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=3)),
    }
)


def _resolve_coordinators(
    hass: HomeAssistant, device_id: str | None
) -> list[DenonX3800HCoordinator]:
    """Resolve target DenonX3800HCoordinator instances from an optional device_id."""
    entries: list[DenonX3800HConfigEntry] = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if hasattr(entry, "runtime_data") and entry.runtime_data is not None
    ]
    if not device_id:
        return [entry.runtime_data for entry in entries]

    device_reg = dr.async_get(hass)
    device = device_reg.async_get(device_id)
    if device is None:
        raise HomeAssistantError(f"Unknown device_id: {device_id}")

    matched = [
        entry.runtime_data
        for entry in entries
        if entry.entry_id in device.config_entries
    ]
    if not matched:
        raise HomeAssistantError(f"Device {device_id} does not belong to {DOMAIN}")
    return matched


def _async_register_services(hass: HomeAssistant) -> None:
    """Register integration-level services once."""
    if not hass.services.has_service(DOMAIN, SERVICE_SEND_COMMAND):

        async def _handle_send_command(call: ServiceCall) -> None:
            command: str = call.data[ATTR_COMMAND]
            coordinators = _resolve_coordinators(hass, call.data.get("device_id"))
            if not coordinators:
                raise HomeAssistantError("No configured Denon AVR-X3800H receivers found")
            for coord in coordinators:
                try:
                    await coord.client.async_send_command(command)
                except DenonX3800HError as err:
                    raise HomeAssistantError(f"Command '{command}' failed: {err}") from err

        hass.services.async_register(
            DOMAIN,
            SERVICE_SEND_COMMAND,
            _handle_send_command,
            schema=SERVICE_SEND_COMMAND_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_SELECT_QUICK_SELECT):

        async def _handle_quick_select(call: ServiceCall) -> None:
            slot: int = call.data[ATTR_QUICK_SELECT]
            zone: int = call.data[ATTR_ZONE]
            coordinators = _resolve_coordinators(hass, call.data.get("device_id"))
            if not coordinators:
                raise HomeAssistantError("No configured Denon AVR-X3800H receivers found")
            for coord in coordinators:
                try:
                    await coord.client.async_select_quick_select(zone, slot)
                except DenonX3800HError as err:
                    raise HomeAssistantError(
                        f"Quick Select {slot} (Zone {zone}) failed: {err}"
                    ) from err

        hass.services.async_register(
            DOMAIN,
            SERVICE_SELECT_QUICK_SELECT,
            _handle_quick_select,
            schema=SERVICE_QUICK_SELECT_SCHEMA,
        )


async def async_setup_entry(hass: HomeAssistant, entry: DenonX3800HConfigEntry) -> bool:
    """Set up Denon AVR-X3800H from a config entry."""
    host: str = entry.data[CONF_HOST]
    http_port: int = entry.data.get(CONF_HTTP_PORT, DEFAULT_HTTP_PORT)
    telnet_port: int = entry.data.get(CONF_TELNET_PORT, DEFAULT_TELNET_PORT)
    use_https: bool = entry.data.get(CONF_USE_HTTPS, DEFAULT_USE_HTTPS)

    use_telnet: bool = entry.options.get(CONF_USE_TELNET, DEFAULT_USE_TELNET)
    zone2_enabled: bool = entry.options.get(CONF_ZONE2, DEFAULT_ZONE2)
    zone3_enabled: bool = entry.options.get(CONF_ZONE3, DEFAULT_ZONE3)
    show_all_sources: bool = entry.options.get(CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES)
    default_interval = DEFAULT_SCAN_INTERVAL if use_telnet else DEFAULT_POLL_INTERVAL_NO_TELNET
    scan_interval: int = entry.options.get(CONF_SCAN_INTERVAL, default_interval)

    session = async_get_clientsession(hass, verify_ssl=False)
    client = DenonX3800HClient(
        host=host,
        http_port=http_port,
        telnet_port=telnet_port,
        use_telnet=use_telnet,
        use_https=use_https,
        show_all_sources=show_all_sources,
        session=session,
    )

    # Fetch static device identity (friendly name, model, MAC, firmware)
    await client.async_fetch_device_info()

    unique_id = entry.unique_id or f"{host.lower()}_{http_port}"
    coordinator = DenonX3800HCoordinator(
        hass,
        client,
        entry_id=entry.entry_id,
        unique_id=unique_id,
        update_interval=timedelta(seconds=scan_interval),
        zone2_enabled=zone2_enabled,
        zone3_enabled=zone3_enabled,
    )

    await coordinator.async_config_entry_first_refresh()
    await coordinator.async_start()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    _async_register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: DenonX3800HConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: DenonX3800HConfigEntry) -> bool:
    """Unload a Denon AVR-X3800H config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: DenonX3800HCoordinator = entry.runtime_data
        await coordinator.async_shutdown_client()

        remaining = [
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.entry_id != entry.entry_id
        ]
        if not remaining:
            hass.services.async_remove(DOMAIN, SERVICE_SEND_COMMAND)
            hass.services.async_remove(DOMAIN, SERVICE_SELECT_QUICK_SELECT)

    return unload_ok
