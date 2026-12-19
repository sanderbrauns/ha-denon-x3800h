"""Button platform for Denon AVR/AVC-X3800H Quick Selects and utility actions."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DenonX3800HConfigEntry
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity


@dataclass(frozen=True, kw_only=True)
class DenonX3800HButtonDescription(ButtonEntityDescription):
    """Describes a Denon AVR-X3800H button entity."""

    press_fn: Callable[[DenonX3800HCoordinator], Awaitable[None]]


def _build_quick_select_descriptions(zone: int) -> list[DenonX3800HButtonDescription]:
    """Build Quick Select 1..4 buttons for a zone."""
    prefix = "" if zone == 1 else f"zone{zone}_"
    return [
        DenonX3800HButtonDescription(
            key=f"{prefix}quick_select_{slot}",
            translation_key=f"{prefix}quick_select_{slot}",
            icon=f"mdi:numeric-{slot}-box-outline",
            press_fn=lambda coord, z=zone, s=slot: coord.client.async_select_quick_select(z, s),
        )
        for slot in (1, 2, 3, 4)
    ]


UTILITY_BUTTON_DESCRIPTIONS: tuple[DenonX3800HButtonDescription, ...] = (
    DenonX3800HButtonDescription(
        key="system_standby",
        translation_key="system_standby",
        icon="mdi:power-standby",
        press_fn=lambda coord: coord.client.async_set_system_standby(),
    ),
    DenonX3800HButtonDescription(
        key="reset_channel_levels",
        translation_key="reset_channel_levels",
        icon="mdi:restore",
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda coord: coord.client.async_reset_channel_levels(),
    ),
    DenonX3800HButtonDescription(
        key="refresh_state",
        translation_key="refresh_state",
        icon="mdi:refresh",
        entity_category=EntityCategory.DIAGNOSTIC,
        press_fn=lambda coord: coord.async_request_refresh(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H button entities."""
    coordinator = entry.runtime_data
    descriptions: list[DenonX3800HButtonDescription] = []
    descriptions.extend(_build_quick_select_descriptions(1))
    if coordinator.zone2_enabled:
        descriptions.extend(_build_quick_select_descriptions(2))
    if coordinator.zone3_enabled:
        descriptions.extend(_build_quick_select_descriptions(3))
    descriptions.extend(UTILITY_BUTTON_DESCRIPTIONS)

    async_add_entities(
        DenonX3800HButton(coordinator, description) for description in descriptions
    )


class DenonX3800HButton(DenonX3800HEntity, ButtonEntity):
    """Button entity for Denon AVR-X3800H actions."""

    entity_description: DenonX3800HButtonDescription

    def __init__(
        self,
        coordinator: DenonX3800HCoordinator,
        description: DenonX3800HButtonDescription,
    ) -> None:
        """Initialize the button entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        """Execute the button action."""
        await self.entity_description.press_fn(self.coordinator)
