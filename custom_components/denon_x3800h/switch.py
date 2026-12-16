"""Switch platform for Denon AVR-X3800H audio toggles."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DenonX3800HConfigEntry
from .api import DenonX3800HClient
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity
from .state import ReceiverState


@dataclass(frozen=True, kw_only=True)
class DenonX3800HSwitchDescription(SwitchEntityDescription):
    """Describes a Denon AVR-X3800H switch entity."""

    value_fn: Callable[[ReceiverState], bool | None]
    set_fn: Callable[[DenonX3800HClient, bool], Awaitable[None]]


SWITCH_DESCRIPTIONS: tuple[DenonX3800HSwitchDescription, ...] = (
    DenonX3800HSwitchDescription(
        key="dynamic_eq",
        translation_key="dynamic_eq",
        icon="mdi:equalizer",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.dynamic_eq,
        set_fn=lambda c, on: c.async_set_dynamic_eq(on),
    ),
    DenonX3800HSwitchDescription(
        key="cinema_eq",
        translation_key="cinema_eq",
        icon="mdi:movie-filter",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.cinema_eq,
        set_fn=lambda c, on: c.async_set_cinema_eq(on),
    ),
    DenonX3800HSwitchDescription(
        key="dialog_level_adjust",
        translation_key="dialog_level_adjust",
        icon="mdi:microphone-variant",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.dialog_level_adjust,
        set_fn=lambda c, on: c.async_set_dialog_level_adjust(on),
    ),
    DenonX3800HSwitchDescription(
        key="subwoofer_level_adjust",
        translation_key="subwoofer_level_adjust",
        icon="mdi:speaker-wireless",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.subwoofer_level_adjust,
        set_fn=lambda c, on: c.async_set_subwoofer_level_adjust(on),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H switch entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        DenonX3800HSwitch(coordinator, description) for description in SWITCH_DESCRIPTIONS
    )


class DenonX3800HSwitch(DenonX3800HEntity, SwitchEntity):
    """Switch entity for Denon AVR-X3800H audio parameters."""

    entity_description: DenonX3800HSwitchDescription

    def __init__(
        self,
        coordinator: DenonX3800HCoordinator,
        description: DenonX3800HSwitchDescription,
    ) -> None:
        """Initialize the switch entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return True if the feature is enabled."""
        return self.entity_description.value_fn(self.receiver_state)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the feature."""
        await self.entity_description.set_fn(self.coordinator.client, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the feature."""
        await self.entity_description.set_fn(self.coordinator.client, False)
