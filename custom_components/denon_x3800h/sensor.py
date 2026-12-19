"""Diagnostic sensor platform for Denon AVR/AVC-X3800H (pure Telnet telemetry)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DenonX3800HConfigEntry
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity
from .state import ReceiverState


@dataclass(frozen=True, kw_only=True)
class DenonX3800HSensorDescription(SensorEntityDescription):
    """Describes a Denon AVR-X3800H diagnostic sensor."""

    value_fn: Callable[[ReceiverState], str | None]


SENSOR_DESCRIPTIONS: tuple[DenonX3800HSensorDescription, ...] = (
    DenonX3800HSensorDescription(
        key="audio_format",
        translation_key="audio_format",
        icon="mdi:surround-sound",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.audio_format,
    ),
    DenonX3800HSensorDescription(
        key="audio_sample_rate",
        translation_key="audio_sample_rate",
        icon="mdi:sine-wave",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.audio_sample_rate,
    ),
    DenonX3800HSensorDescription(
        key="audio_input_signal",
        translation_key="audio_input_signal",
        icon="mdi:speaker-multiple",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.audio_input_signal,
    ),
    DenonX3800HSensorDescription(
        key="telnet_status",
        translation_key="telnet_status",
        icon="mdi:lan-connect",
        device_class=SensorDeviceClass.ENUM,
        options=["connected", "disconnected"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: "connected" if s.telnet_connected else "disconnected",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H diagnostic sensor entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        DenonX3800HSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS
    )


class DenonX3800HSensor(DenonX3800HEntity, SensorEntity):
    """Diagnostic sensor entity for Denon AVR-X3800H."""

    entity_description: DenonX3800HSensorDescription

    def __init__(
        self,
        coordinator: DenonX3800HCoordinator,
        description: DenonX3800HSensorDescription,
    ) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        """Keep the Telnet connection status sensor available even when disconnected."""
        if self.entity_description.key == "telnet_status":
            return True
        return super().available

    @property
    def native_value(self) -> str | None:
        """Return current sensor value."""
        return self.entity_description.value_fn(self.receiver_state)
