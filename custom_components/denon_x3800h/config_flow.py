"""Config and options flows for the pure-Telnet Denon AVR/AVC-X3800H integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.core import callback

from .api import DenonConnectionError, DenonX3800HClient, DenonX3800HError
from .const import (
    CONF_SHOW_ALL_SOURCES,
    CONF_TELNET_PORT,
    CONF_ZONE2,
    CONF_ZONE3,
    DEFAULT_NAME,
    DEFAULT_SHOW_ALL_SOURCES,
    DEFAULT_TELNET_PORT,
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
            vol.Optional(
                CONF_TELNET_PORT, default=d.get(CONF_TELNET_PORT, DEFAULT_TELNET_PORT)
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Optional(CONF_ZONE2, default=d.get(CONF_ZONE2, DEFAULT_ZONE2)): bool,
            vol.Optional(CONF_ZONE3, default=d.get(CONF_ZONE3, DEFAULT_ZONE3)): bool,
            vol.Optional(
                CONF_SHOW_ALL_SOURCES,
                default=d.get(CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES),
            ): bool,
        }
    )


class DenonX3800HConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Denon AVR/AVC-X3800H (Telnet)."""

    VERSION = 1

    async def _async_validate_input(self, user_input: dict[str, Any]) -> tuple[str, str]:
        """Validate Telnet connectivity and return (title, unique_id)."""
        host = user_input[CONF_HOST].strip()
        telnet_port = user_input.get(CONF_TELNET_PORT, DEFAULT_TELNET_PORT)

        client = DenonX3800HClient(host=host, telnet_port=telnet_port)
        await client.async_probe()

        title = f"{DEFAULT_NAME} ({host})"
        unique_id = f"{host.lower()}_{telnet_port}"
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
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception validating Denon AVR-X3800H Telnet")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                data = {
                    CONF_HOST: user_input[CONF_HOST].strip(),
                    CONF_TELNET_PORT: user_input.get(CONF_TELNET_PORT, DEFAULT_TELNET_PORT),
                }
                options = {
                    CONF_ZONE2: user_input.get(CONF_ZONE2, DEFAULT_ZONE2),
                    CONF_ZONE3: user_input.get(CONF_ZONE3, DEFAULT_ZONE3),
                    CONF_SHOW_ALL_SOURCES: user_input.get(
                        CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES
                    ),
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
        """Allow updating host and Telnet port without removing the integration."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        defaults = {**entry.data, **entry.options}

        if user_input is not None:
            try:
                await self._async_validate_input(user_input)
            except DenonConnectionError:
                errors["base"] = "cannot_connect"
            except DenonX3800HError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception reconfiguring Denon AVR-X3800H")
                errors["base"] = "unknown"
            else:
                new_data = {
                    CONF_HOST: user_input[CONF_HOST].strip(),
                    CONF_TELNET_PORT: user_input.get(CONF_TELNET_PORT, DEFAULT_TELNET_PORT),
                }
                new_options = {
                    **entry.options,
                    CONF_ZONE2: user_input.get(CONF_ZONE2, DEFAULT_ZONE2),
                    CONF_ZONE3: user_input.get(CONF_ZONE3, DEFAULT_ZONE3),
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
    """Handle runtime options for Denon AVR/AVC-X3800H."""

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
                vol.Optional(CONF_ZONE2, default=opts.get(CONF_ZONE2, DEFAULT_ZONE2)): bool,
                vol.Optional(CONF_ZONE3, default=opts.get(CONF_ZONE3, DEFAULT_ZONE3)): bool,
                vol.Optional(
                    CONF_SHOW_ALL_SOURCES,
                    default=opts.get(CONF_SHOW_ALL_SOURCES, DEFAULT_SHOW_ALL_SOURCES),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
