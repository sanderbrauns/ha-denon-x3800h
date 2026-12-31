"""Number platform for Denon AVR/AVC-X3800H channel trims, speaker distances, tone, delay & timers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import DenonX3800HConfigEntry
from .api import DenonX3800HClient
from .const import (
    DISTANCE_MAX_M,
    DISTANCE_MIN_M,
    DISTANCE_STEP_M,
    TRIM_MAX_DB,
    TRIM_MIN_DB,
    TRIM_STEP_DB,
)
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity
from .state import ReceiverState


@dataclass(frozen=True, kw_only=True)
class DenonX3800HNumberDescription(NumberEntityDescription):
    """Describes a Denon AVR-X3800H numeric control entity."""

    value_fn: Callable[[ReceiverState], float | None]
    set_fn: Callable[[DenonX3800HClient, float], Awaitable[None]]


# Core speaker channels enabled by default (5.1.2 layout); extra layout channels are
# registered disabled by default so users with 7.1.4 / Height / Top setups can enable them.
_DEFAULT_LEVEL_CHANNELS: tuple[str, ...] = (
    "front_left",
    "front_right",
    "surround_left",
    "surround_right",
    "front_dolby_left",
    "front_dolby_right",
)

_OPTIONAL_LEVEL_CHANNELS: tuple[str, ...] = (
    "surround_back_left",
    "surround_back_right",
    "front_height_left",
    "front_height_right",
    "top_front_left",
    "top_front_right",
    "top_middle_left",
    "top_middle_right",
    "top_rear_left",
    "top_rear_right",
    "rear_height_left",
    "rear_height_right",
)

_DEFAULT_DISTANCE_CHANNELS: tuple[str, ...] = (
    "front_left",
    "front_right",
    "center",
    "surround_left",
    "surround_right",
    "front_dolby_left",
    "front_dolby_right",
    "subwoofer_1",
)

_OPTIONAL_DISTANCE_CHANNELS: tuple[str, ...] = (
    "subwoofer_2",
    "subwoofer_3",
    "subwoofer_4",
    "surround_back_left",
    "surround_back_right",
    "front_height_left",
    "front_height_right",
    "top_front_left",
    "top_front_right",
    "top_middle_left",
    "top_middle_right",
    "top_rear_left",
    "top_rear_right",
    "rear_height_left",
    "rear_height_right",
)


def _channel_level_description(
    channel_key: str, *, enabled_default: bool
) -> DenonX3800HNumberDescription:
    """Build a Channel Volume (-12.0..+12.0 dB) number entity description."""
    return DenonX3800HNumberDescription(
        key=f"{channel_key}_level",
        translation_key=f"{channel_key}_level",
        icon="mdi:speaker",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=enabled_default,
        native_min_value=TRIM_MIN_DB,
        native_max_value=TRIM_MAX_DB,
        native_step=TRIM_STEP_DB,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
        value_fn=lambda s, ck=channel_key: s.audio_eq.channel_levels_db.get(ck),
        set_fn=lambda c, val, ck=channel_key: c.async_set_channel_level_db(ck, val),
    )


def _channel_distance_description(
    channel_key: str, *, enabled_default: bool
) -> DenonX3800HNumberDescription:
    """Build a Speaker Distance (0.00..18.00 m) number entity description."""
    return DenonX3800HNumberDescription(
        key=f"{channel_key}_distance",
        translation_key=f"{channel_key}_distance",
        icon="mdi:ruler",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=enabled_default,
        native_min_value=DISTANCE_MIN_M,
        native_max_value=DISTANCE_MAX_M,
        native_step=DISTANCE_STEP_M,
        native_unit_of_measurement="m",
        mode=NumberMode.SLIDER,
        value_fn=lambda s, ck=channel_key: s.audio_eq.channel_distances_m.get(ck),
        set_fn=lambda c, val, ck=channel_key: c.async_set_channel_distance_m(ck, val),
    )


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
    *(_channel_level_description(ch, enabled_default=True) for ch in _DEFAULT_LEVEL_CHANNELS),
    *(_channel_level_description(ch, enabled_default=False) for ch in _OPTIONAL_LEVEL_CHANNELS),
    *(_channel_distance_description(ch, enabled_default=True) for ch in _DEFAULT_DISTANCE_CHANNELS),
    *(
        _channel_distance_description(ch, enabled_default=False)
        for ch in _OPTIONAL_DISTANCE_CHANNELS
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


class DenonX3800HNumber(DenonX3800HEntity, NumberEntity, RestoreEntity):
    """Number entity for dB trims, speaker distances, tone, delay, and timers."""

    entity_description: DenonX3800HNumberDescription

    def __init__(
        self,
        coordinator: DenonX3800HCoordinator,
        description: DenonX3800HNumberDescription,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._restored_value: float | None = None

    async def async_added_to_hass(self) -> None:
        """Restore last known numeric value across restarts until live AVR state arrives."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None and last_state.state not in (None, "unknown", "unavailable"):
            try:
                self._restored_value = float(last_state.state)
            except (TypeError, ValueError):
                self._restored_value = None

    @property
    def native_value(self) -> float | None:
        """Return current numeric value (live AVR state preferred)."""
        live = self.entity_description.value_fn(self.receiver_state)
        if live is not None:
            return live
        return self._restored_value

    async def async_set_native_value(self, value: float) -> None:
        """Apply numeric value on the receiver."""
        await self.entity_description.set_fn(self.coordinator.client, value)
        self._restored_value = float(value)
