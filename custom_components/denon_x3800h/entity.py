"""Base entity for the Denon AVR/AVC-X3800H pure-Telnet integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import DenonX3800HCoordinator
from .state import ReceiverState


class DenonX3800HEntity(CoordinatorEntity[DenonX3800HCoordinator]):
    """Shared base entity linking all platforms to the Denon AVR/AVC-X3800H device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: DenonX3800HCoordinator, unique_suffix: str) -> None:
        """Initialize the base entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_unique_id}_{unique_suffix}"

    @property
    def receiver_state(self) -> ReceiverState:
        """Return the latest receiver state."""
        return self.coordinator.data or self.coordinator.client.state

    @property
    def available(self) -> bool:
        """Entity is available while the Telnet stream is connected."""
        return self.coordinator.client.telnet_connected

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant DeviceInfo for the Denon X3800H."""
        meta = self.receiver_state.device
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.device_unique_id)},
            manufacturer=MANUFACTURER,
            model=meta.model_name,
            name=meta.friendly_name,
        )
