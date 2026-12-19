"""Switch platform for Denon AVR/AVC-X3800H audio, HDMI, and system toggles."""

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
        key="audyssey_lfc",
        translation_key="audyssey_lfc",
        icon="mdi:wave",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.audyssey_lfc,
        set_fn=lambda c, on: c.async_set_audyssey_lfc(on),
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
        key="loudness_management",
        translation_key="loudness_management",
        icon="mdi:volume-high",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.loudness_management,
        set_fn=lambda c, on: c.async_set_loudness_management(on),
    ),
    DenonX3800HSwitchDescription(
        key="speaker_virtualizer",
        translation_key="speaker_virtualizer",
        icon="mdi:surround-sound-5-1",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.speaker_virtualizer,
        set_fn=lambda c, on: c.async_set_speaker_virtualizer(on),
    ),
    DenonX3800HSwitchDescription(
        key="tone_control",
        translation_key="tone_control",
        icon="mdi:tune",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.tone_control,
        set_fn=lambda c, on: c.async_set_tone_control(on),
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
    DenonX3800HSwitchDescription(
        key="tactile_transducer",
        translation_key="tactile_transducer",
        icon="mdi:vibrate",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.tactile_transducer,
        set_fn=lambda c, on: c.async_set_tactile_transducer(on),
    ),
    DenonX3800HSwitchDescription(
        key="auto_lip_sync",
        translation_key="auto_lip_sync",
        icon="mdi:sync",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.auto_lip_sync,
        set_fn=lambda c, on: c.async_set_auto_lip_sync(on),
    ),
    DenonX3800HSwitchDescription(
        key="all_zone_stereo",
        translation_key="all_zone_stereo",
        icon="mdi:speaker-group",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.all_zone_stereo,
        set_fn=lambda c, on: c.async_set_all_zone_stereo(on),
    ),
    DenonX3800HSwitchDescription(
        key="hdmi_passthrough",
        translation_key="hdmi_passthrough",
        icon="mdi:hdmi-port",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.video_device.hdmi_passthrough,
        set_fn=lambda c, on: c.async_set_hdmi_passthrough(on),
    ),
    DenonX3800HSwitchDescription(
        key="hdmi_control",
        translation_key="hdmi_control",
        icon="mdi:remote",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.video_device.hdmi_control,
        set_fn=lambda c, on: c.async_set_hdmi_control(on),
    ),
    DenonX3800HSwitchDescription(
        key="hdmi_arc",
        translation_key="hdmi_arc",
        icon="mdi:audio-input-stereo-minijack",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.video_device.hdmi_arc,
        set_fn=lambda c, on: c.async_set_hdmi_arc(on),
    ),
    DenonX3800HSwitchDescription(
        key="hdmi_upscaler",
        translation_key="hdmi_upscaler",
        icon="mdi:high-definition-box",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.video_device.hdmi_upscaler,
        set_fn=lambda c, on: c.async_set_hdmi_upscaler(on),
    ),
    DenonX3800HSwitchDescription(
        key="setup_lock",
        translation_key="setup_lock",
        icon="mdi:lock-outline",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.video_device.setup_lock,
        set_fn=lambda c, on: c.async_set_setup_lock(on),
    ),
    DenonX3800HSwitchDescription(
        key="channel_level_monitoring",
        translation_key="channel_level_monitoring",
        icon="mdi:chart-bar",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda s: s.audio_eq.channel_level_monitoring,
        set_fn=lambda c, on: c.async_set_channel_level_monitoring(on),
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
    """Switch entity for Denon AVR-X3800H audio, video, and device toggles."""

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
