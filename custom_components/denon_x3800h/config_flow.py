"""Config and options flows for the Denon AVR-X3800H integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DenonConnectionError, DenonX3800HClient, DenonX3800HError
from .const import (
    CONF_HTTP_PORT,
    CONF_SCAN_INTERVAL,
    CONF_SHOW_ALL_SOURCES,
    CONF_TELNET_PORT,
    CONF_USE_HTTPS,
    CONF_USE_TELNET,
    CONF_ZONE2,
    CONF_ZONE3,
    DEFAULT_HTTP_PORT,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SHOW_ALL_SOURCES,
    DEFAULT_TELNET_PORT,
    DEFAULT_USE_HTTPS,
    DEFAULT_USE_TELNET,
    DEFAULT_ZONE2,
    DEFAULT_ZONE3,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


def _build_user_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    """Build the voluptuous schema for initial setup or reconfiguration."""
    d = defaults or {}
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=d.get(CONF_HOST, "")): str,
            vol.Optional(CONF_HTTP_PORT, default=d.get(CONF_HTTP_PORT, DEFAULT_HTTP_PORT)): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=65535)
            ),
            vol.Optional(
                CONF_TELNET_PORT, default=d.get(CONF_TELNET_PORT, DEFAULT_TELNET_PORT)
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Optional(
                CONF_USE_TELNET, default=d.get(CONF_USE_TELNET, DEFAULT_USE_TELNET)
            ): bool,
            vol.Optional(CONF_USE_HTTPS, default=d.get(CONF_USE_HTTPS, DEFAULT_USE_HTTPS)): bool,
            vol.Optional(CONF_ZONE2, default=d.get(CONF_ZONE2, DEFAULT_ZONE2)): bool,
            vol.Optional(CONF_ZONE3, default=d.get(CONF_ZONE3, DEFAULT_ZONE3)): bool,
            vol.Optional(
                CONF_SHOW_ALL_SOURCES,
                default=d.get(CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES),
            ): bool,
        }
    )


class DenonX3800HConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Denon AVR-X3800H."""

    VERSION = 1

    async def _async_validate_input(self, user_input: dict[str, Any]) -> tuple[str, str]:
        """Validate connectivity and return (title, unique_id)."""
        host = user_input[CONF_HOST].strip()
        http_port = user_input.get(CONF_HTTP_PORT, DEFAULT_HTTP_PORT)
        telnet_port = user_input.get(CONF_TELNET_PORT, DEFAULT_TELNET_PORT)
        use_telnet = user_input.get(CONF_USE_TELNET, DEFAULT_USE_TELNET)
        use_https = user_input.get(CONF_USE_HTTPS, DEFAULT_USE_HTTPS)

        session = async_get_clientsession(self.hass, verify_ssl=False)
        client = DenonX3800HClient(
            host=host,
            http_port=http_port,
            telnet_port=telnet_port,
            use_telnet=use_telnet,
            use_https=use_https,
            session=session,
        )
        device_info = await client.async_fetch_device_info()
        await client.async_poll_http()

        title = device_info.friendly_name or DEFAULT_NAME
        unique_id = (
            device_info.mac_address.replace(":", "").lower()
            if device_info.mac_address
            else f"{host.lower()}_{http_port}"
        )
        return title, unique_id

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                title, unique_id = await self._async_validate_input(user_input)
            except DenonConnectionError:
                errors["base"] = "cannot_connect"
            except DenonX3800HError:
                errors["base"] = "invalid_response"
            except Exception:
                _LOGGER.exception("Unexpected exception validating Denon AVR-X3800H")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                data = {
                    CONF_HOST: user_input[CONF_HOST].strip(),
                    CONF_HTTP_PORT: user_input[CONF_HTTP_PORT],
                    CONF_TELNET_PORT: user_input[CONF_TELNET_PORT],
                    CONF_USE_HTTPS: user_input[CONF_USE_HTTPS],
                }
                options = {
                    CONF_USE_TELNET: user_input[CONF_USE_TELNET],
                    CONF_ZONE2: user_input[CONF_ZONE2],
                    CONF_ZONE3: user_input[CONF_ZONE3],
                    CONF_SHOW_ALL_SOURCES: user_input.get(
                        CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES
                    ),
                    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                }
                return self.async_create_entry(title=title, data=data, options=options)

        return self.async_show_form(
            step_id="user",
            data_schema=_build_user_schema(user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow reconfiguring host and ports without removing the integration."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        defaults = {**entry.data, **entry.options}

        if user_input is not None:
            try:
                _, unique_id = await self._async_validate_input(user_input)
            except DenonConnectionError:
                errors["base"] = "cannot_connect"
            except DenonX3800HError:
                errors["base"] = "invalid_response"
            except Exception:
                _LOGGER.exception("Unexpected exception reconfiguring Denon AVR-X3800H")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_mismatch()
                new_data = {
                    CONF_HOST: user_input[CONF_HOST].strip(),
                    CONF_HTTP_PORT: user_input[CONF_HTTP_PORT],
                    CONF_TELNET_PORT: user_input[CONF_TELNET_PORT],
                    CONF_USE_HTTPS: user_input[CONF_USE_HTTPS],
                }
                new_options = {
                    **entry.options,
                    CONF_USE_TELNET: user_input[CONF_USE_TELNET],
                    CONF_ZONE2: user_input[CONF_ZONE2],
                    CONF_ZONE3: user_input[CONF_ZONE3],
                    CONF_SHOW_ALL_SOURCES: user_input.get(
                        CONF_SHOW_ALL_SOURCES,
                        entry.options.get(CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES),
                    ),
                }
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates=new_data,
                    options=new_options,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_build_user_schema(user_input or defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return DenonX3800HOptionsFlow(config_entry)


class DenonX3800HOptionsFlow(OptionsFlow):
    """Handle runtime options for Denon AVR-X3800H."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage integration options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        opts = self._config_entry.options
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_USE_TELNET, default=opts.get(CONF_USE_TELNET, DEFAULT_USE_TELNET)
                ): bool,
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=600)),
                vol.Optional(CONF_ZONE2, default=opts.get(CONF_ZONE2, DEFAULT_ZONE2)): bool,
                vol.Optional(CONF_ZONE3, default=opts.get(CONF_ZONE3, DEFAULT_ZONE3)): bool,
                vol.Optional(
                    CONF_SHOW_ALL_SOURCES,
                    default=opts.get(CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
