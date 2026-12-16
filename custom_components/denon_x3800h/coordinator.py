"""Hybrid Telnet push + HTTP reconciliation coordinator for Denon AVR-X3800H."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DenonX3800HClient, DenonX3800HError
from .const import DOMAIN
from .state import ReceiverState

_LOGGER = logging.getLogger(__name__)


class DenonX3800HCoordinator(DataUpdateCoordinator[ReceiverState]):
    """Coordinate real-time Telnet events and periodic HTTP reconciliation."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: DenonX3800HClient,
        *,
        entry_id: str,
        unique_id: str,
        update_interval: timedelta,
        zone2_enabled: bool = True,
        zone3_enabled: bool = True,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{client.host}",
            update_interval=update_interval,
        )
        self.client = client
        self.entry_id = entry_id
        self.device_unique_id = unique_id
        self.zone2_enabled = zone2_enabled
        self.zone3_enabled = zone3_enabled
        self._unsub_callback: Callable[[], None] | None = None

    async def async_start(self) -> None:
        """Register Telnet push callback and start persistent Telnet connection."""
        if self._unsub_callback is None:
            self._unsub_callback = self.client.register_callback(self._handle_push_update)
        await self.client.async_start()

    async def async_shutdown_client(self) -> None:
        """Unregister callbacks and cleanly close the client."""
        if self._unsub_callback is not None:
            self._unsub_callback()
            self._unsub_callback = None
        await self.client.async_close()

    @callback
    def _handle_push_update(self, state: ReceiverState) -> None:
        """Handle real-time state updates pushed over Telnet."""
        self.async_set_updated_data(state)

    async def _async_update_data(self) -> ReceiverState:
        """Poll HTTP AppCommand endpoints to reconcile full state and telemetry."""
        try:
            return await self.client.async_poll_http()
        except DenonX3800HError as err:
            if self.client.telnet_connected:
                _LOGGER.debug(
                    "HTTP reconciliation failed for %s while Telnet is active: %s",
                    self.client.host,
                    err,
                )
                return self.client.state
            raise UpdateFailed(
                f"Failed to communicate with Denon AVR-X3800H at {self.client.host}: {err}"
            ) from err
