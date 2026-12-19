"""Pure Telnet push coordinator for the Denon AVR/AVC-X3800H integration."""

from __future__ import annotations

from collections.abc import Callable
import logging

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import DenonX3800HClient
from .const import DOMAIN
from .state import ReceiverState

_LOGGER = logging.getLogger(__name__)


class DenonX3800HCoordinator(DataUpdateCoordinator[ReceiverState]):
    """Push-driven coordinator backed solely by Denon Telnet (TCP port 23)."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: DenonX3800HClient,
        *,
        entry_id: str,
        unique_id: str,
        zone2_enabled: bool = True,
        zone3_enabled: bool = True,
    ) -> None:
        """Initialize the pure Telnet coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{client.host}",
            update_interval=None,
        )
        self.client = client
        self.entry_id = entry_id
        self.device_unique_id = unique_id
        self.zone2_enabled = zone2_enabled
        self.zone3_enabled = zone3_enabled
        self.data = client.state
        self._unsub_callback: Callable[[], None] | None = None

    async def async_start(self) -> None:
        """Register Telnet push callback and start the persistent Telnet stream."""
        if self._unsub_callback is None:
            self._unsub_callback = self.client.register_callback(self._handle_push_update)
        await self.client.async_start()

    async def async_shutdown_client(self) -> None:
        """Unregister callbacks and cleanly close the Telnet socket."""
        if self._unsub_callback is not None:
            self._unsub_callback()
            self._unsub_callback = None
        await self.client.async_close()

    @callback
    def _handle_push_update(self, state: ReceiverState) -> None:
        """Push every Telnet state change immediately to all entities."""
        self.async_set_updated_data(state)

    async def _async_update_data(self) -> ReceiverState:
        """Re-issue Telnet status queries on demand (e.g. Refresh State button)."""
        if self.client.telnet_connected:
            await self.client.async_refresh()
        return self.client.state
