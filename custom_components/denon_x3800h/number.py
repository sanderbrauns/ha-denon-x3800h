"""Number platform for Denon AVR/AVC-X3800H trims, tone, delay, transducer & sleep timers."""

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
    """Describes a Denon AVR-X3800H numeric control entity."""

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
        key="subwoofer_global_level",
        translation_key="subwoofer_global_level",
        icon="mdi:speaker-wireless",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.subwoofer_global_level_db,
        set_fn=lambda c, val: c.async_set_subwoofer_global_level_db(val),
    ),
    DenonX3800HNumberDescription(
        key="center_level",
        translation_key="center_level",
        icon="mdi:speaker",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.center_level_db,
        set_fn=lambda c, val: c.async_set_center_level_db(val),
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
    DenonX3800HNumberDescription(
        key="bass",
        translation_key="bass",
        icon="mdi:equalizer",
        entity_category=EntityCategory.CONFIG,
        native_min_value=-6.0,
        native_max_value=6.0,
        native_step=1.0,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.bass_db,
        set_fn=lambda c, val: c.async_set_bass_db(val),
    ),
    DenonX3800HNumberDescription(
        key="treble",
        translation_key="treble",
        icon="mdi:equalizer",
        entity_category=EntityCategory.CONFIG,
        native_min_value=-6.0,
        native_max_value=6.0,
        native_step=1.0,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.treble_db,
        set_fn=lambda c, val: c.async_set_treble_db(val),
    ),
    DenonX3800HNumberDescription(
        key="balance",
        translation_key="balance",
        icon="mdi:scale-balance",
        entity_category=EntityCategory.CONFIG,
        native_min_value=-12.0,
        native_max_value=12.0,
        native_step=1.0,
        mode=NumberMode.SLIDER,
        value_fn=lambda s: float(s.audio_eq.balance) if s.audio_eq.balance is not None else None,
        set_fn=lambda c, val: c.async_set_balance(int(val)),
    ),
    DenonX3800HNumberDescription(
        key="audio_delay",
        translation_key="audio_delay",
        icon="mdi:timer-outline",
        entity_category=EntityCategory.CONFIG,
        native_min_value=0.0,
        native_max_value=500.0,
        native_step=1.0,
        native_unit_of_measurement="ms",
        mode=NumberMode.BOX,
        value_fn=lambda s: (
            float(s.audio_eq.audio_delay_ms) if s.audio_eq.audio_delay_ms is not None else None
        ),
        set_fn=lambda c, val: c.async_set_audio_delay_ms(int(val)),
    ),
    DenonX3800HNumberDescription(
        key="tactile_transducer_level",
        translation_key="tactile_transducer_level",
        icon="mdi:vibrate",
        entity_category=EntityCategory.CONFIG,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.tactile_transducer_level_db,
        set_fn=lambda c, val: c.async_set_tactile_transducer_level_db(val),
    ),
    DenonX3800HNumberDescription(
        key="audyssey_lfc_containment",
        translation_key="audyssey_lfc_containment",
        icon="mdi:wave",
        entity_category=EntityCategory.CONFIG,
        native_min_value=1.0,
        native_max_value=7.0,
        native_step=1.0,
        mode=NumberMode.SLIDER,
        value_fn=lambda s: (
            float(s.audio_eq.audyssey_lfc_containment)
            if s.audio_eq.audyssey_lfc_containment is not None
            else None
        ),
        set_fn=lambda c, val: c.async_set_audyssey_lfc_containment(int(val)),
    ),
    DenonX3800HNumberDescription(
        key="bluetooth_transmitter_level",
        translation_key="bluetooth_transmitter_level",
        icon="mdi:bluetooth-audio",
        entity_category=EntityCategory.CONFIG,
        native_min_value=-50.0,
        native_max_value=10.0,
        native_step=1.0,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s: s.audio_eq.bluetooth_transmitter_level_db,
        set_fn=lambda c, val: c.async_set_bt_transmitter_level_db(val),
    ),
    DenonX3800HNumberDescription(
        key="sleep_timer",
        translation_key="sleep_timer",
        icon="mdi:sleep",
        entity_category=EntityCategory.CONFIG,
        native_min_value=0.0,
        native_max_value=120.0,
        native_step=10.0,
        native_unit_of_measurement="min",
        mode=NumberMode.BOX,
        value_fn=lambda s: (
            float(s.zones[1].sleep_timer_min) if s.zones[1].sleep_timer_min is not None else None
        ),
        set_fn=lambda c, val: c.async_set_sleep_timer(1, int(val)),
    ),
)

ZONE2_SLEEP_DESCRIPTION = DenonX3800HNumberDescription(
    key="zone_2_sleep_timer",
    translation_key="zone_2_sleep_timer",
    icon="mdi:sleep",
    entity_category=EntityCategory.CONFIG,
    native_min_value=0.0,
    native_max_value=120.0,
    native_step=10.0,
    native_unit_of_measurement="min",
    mode=NumberMode.BOX,
    value_fn=lambda s: (
        float(s.zones[2].sleep_timer_min) if s.zones[2].sleep_timer_min is not None else None
    ),
    set_fn=lambda c, val: c.async_set_sleep_timer(2, int(val)),
)

ZONE3_SLEEP_DESCRIPTION = DenonX3800HNumberDescription(
    key="zone_3_sleep_timer",
    translation_key="zone_3_sleep_timer",
    icon="mdi:sleep",
    entity_category=EntityCategory.CONFIG,
    native_min_value=0.0,
    native_max_value=120.0,
    native_step=10.0,
    native_unit_of_measurement="min",
    mode=NumberMode.BOX,
    value_fn=lambda s: (
        float(s.zones[3].sleep_timer_min) if s.zones[3].sleep_timer_min is not None else None
    ),
    set_fn=lambda c, val: c.async_set_sleep_timer(3, int(val)),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H number entities."""
    coordinator = entry.runtime_data
    descriptions: list[DenonX3800HNumberDescription] = list(NUMBER_DESCRIPTIONS)
    if coordinator.zone2_enabled:
        descriptions.append(ZONE2_SLEEP_DESCRIPTION)
    if coordinator.zone3_enabled:
        descriptions.append(ZONE3_SLEEP_DESCRIPTION)
    async_add_entities(
        DenonX3800HNumber(coordinator, description) for description in descriptions
    )


class DenonX3800HNumber(DenonX3800HEntity, NumberEntity):
    """Number entity for dB trims, delay, and timers on Denon AVR-X3800H."""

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
        """Return current numeric value."""
        return self.entity_description.value_fn(self.receiver_state)

    async def async_set_native_value(self, value: float) -> None:
        """Apply numeric value on the receiver."""
        await self.entity_description.set_fn(self.coordinator.client, value)
