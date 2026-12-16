"""Number platform for Denon AVR-X3800H 4x independent subwoofer & dialog trims."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DenonX3800HConfigEntry
from .api import DenonX3800HClient
from .const import TRIM_MAX_DB, TRIM_MIN_DB, TRIM_STEP_DB
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity
from .state import ReceiverState


@dataclass(frozen=True, kw_only=True)
class DenonX3800HNumberDescription(NumberEntityDescription):
    """Describes a Denon AVR-X3800H numeric level trim entity."""

    value_fn: Callable[[ReceiverState], float | None]
    set_fn: Callable[[DenonX3800HClient, float], Awaitable[None]]


NUMBER_DESCRIPTIONS: tuple[DenonX3800HNumberDescription, ...] = (
    DenonX3800HNumberDescription(
        key="subwoofer_1_level",
        translation_key="subwoofer_1_level",
        icon="mdi:speaker",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.subwoofer_levels_db.get(1),
        set_fn=lambda c, val: c.async_set_subwoofer_level_db(1, val),
    ),
    DenonX3800HNumberDescription(
        key="subwoofer_2_level",
        translation_key="subwoofer_2_level",
        icon="mdi:speaker",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.subwoofer_levels_db.get(2),
        set_fn=lambda c, val: c.async_set_subwoofer_level_db(2, val),
    ),
    DenonX3800HNumberDescription(
        key="subwoofer_3_level",
        translation_key="subwoofer_3_level",
        icon="mdi:speaker",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.subwoofer_levels_db.get(3),
        set_fn=lambda c, val: c.async_set_subwoofer_level_db(3, val),
    ),
    DenonX3800HNumberDescription(
        key="subwoofer_4_level",
        translation_key="subwoofer_4_level",
        icon="mdi:speaker",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.subwoofer_levels_db.get(4),
        set_fn=lambda c, val: c.async_set_subwoofer_level_db(4, val),
    ),
    DenonX3800HNumberDescription(
        key="dialog_level",
        translation_key="dialog_level",
        icon="mdi:account-voice",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.dialog_level_db,
        set_fn=lambda c, val: c.async_set_dialog_level_db(val),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H number entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        DenonX3800HNumber(coordinator, description) for description in NUMBER_DESCRIPTIONS
    )


class DenonX3800HNumber(DenonX3800HEntity, NumberEntity):
    """Number entity for dB level trims on Denon AVR-X3800H."""

    entity_description: DenonX3800HNumberDescription

    def __init__(
        self,
        coordinator: DenonX3800HCoordinator,
        description: DenonX3800HNumberDescription,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        """Return current level in dB."""
        return self.entity_description.value_fn(self.receiver_state)

    async def async_set_native_value(self, value: float) -> None:
        """Set level in dB on the receiver."""
        await self.entity_description.set_fn(self.coordinator.client, value)
