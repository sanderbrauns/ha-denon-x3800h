"""Select platform for Denon AVR-X3800H audio, room EQ, video, and device settings."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DenonX3800HConfigEntry
from .api import DenonX3800HClient
from .const import (
    AUDYSSEY_MULTEQ_REVERSE,
    DIALOGUE_ENHANCER_REVERSE,
    DIMMER_REVERSE,
    DIRAC_FILTER_REVERSE,
    DYNAMIC_VOLUME_REVERSE,
    ECO_MODE_REVERSE,
    HDMI_OUTPUT_REVERSE,
    REF_LEVEL_OFFSET_REVERSE,
    RESTORER_REVERSE,
    SPEAKER_PRESET_REVERSE,
)
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity
from .state import ReceiverState


@dataclass(frozen=True, kw_only=True)
class DenonX3800HSelectDescription(SelectEntityDescription):
    """Describes a Denon AVR-X3800H select entity."""

    value_fn: Callable[[ReceiverState], str | None]
    select_fn: Callable[[DenonX3800HClient, str], Awaitable[None]]


SELECT_DESCRIPTIONS: tuple[DenonX3800HSelectDescription, ...] = (
    DenonX3800HSelectDescription(
        key="speaker_preset",
        translation_key="speaker_preset",
        icon="mdi:speaker-multiple",
        entity_category=EntityCategory.CONFIG,
        options=list(SPEAKER_PRESET_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.speaker_preset,
        select_fn=lambda c, opt: c.async_set_speaker_preset(opt),
    ),
    DenonX3800HSelectDescription(
        key="audyssey_multeq",
        translation_key="audyssey_multeq",
        icon="mdi:sine-wave",
        entity_category=EntityCategory.CONFIG,
        options=list(AUDYSSEY_MULTEQ_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.audyssey_multeq,
        select_fn=lambda c, opt: c.async_set_audyssey_multeq(opt),
    ),
    DenonX3800HSelectDescription(
        key="dirac_filter",
        translation_key="dirac_filter",
        icon="mdi:waveform",
        entity_category=EntityCategory.CONFIG,
        options=list(DIRAC_FILTER_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.dirac_filter,
        select_fn=lambda c, opt: c.async_set_dirac_filter(opt),
    ),
    DenonX3800HSelectDescription(
        key="dynamic_volume",
        translation_key="dynamic_volume",
        icon="mdi:volume-equal",
        entity_category=EntityCategory.CONFIG,
        options=list(DYNAMIC_VOLUME_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.dynamic_volume,
        select_fn=lambda c, opt: c.async_set_dynamic_volume(opt),
    ),
    DenonX3800HSelectDescription(
        key="ref_level_offset",
        translation_key="ref_level_offset",
        icon="mdi:tune-vertical",
        entity_category=EntityCategory.CONFIG,
        options=list(REF_LEVEL_OFFSET_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.ref_level_offset,
        select_fn=lambda c, opt: c.async_set_ref_level_offset(opt),
    ),
    DenonX3800HSelectDescription(
        key="dialogue_enhancer",
        translation_key="dialogue_enhancer",
        icon="mdi:account-voice",
        entity_category=EntityCategory.CONFIG,
        options=list(DIALOGUE_ENHANCER_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.dialogue_enhancer,
        select_fn=lambda c, opt: c.async_set_dialogue_enhancer(opt),
    ),
    DenonX3800HSelectDescription(
        key="audio_restorer",
        translation_key="audio_restorer",
        icon="mdi:music-note-plus",
        entity_category=EntityCategory.CONFIG,
        options=list(RESTORER_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.audio_restorer,
        select_fn=lambda c, opt: c.async_set_audio_restorer(opt),
    ),
    DenonX3800HSelectDescription(
        key="hdmi_output",
        translation_key="hdmi_output",
        icon="mdi:video-input-hdmi",
        entity_category=EntityCategory.CONFIG,
        options=list(HDMI_OUTPUT_REVERSE.keys()),
        value_fn=lambda s: s.video_device.hdmi_output,
        select_fn=lambda c, opt: c.async_set_hdmi_output(opt),
    ),
    DenonX3800HSelectDescription(
        key="eco_mode",
        translation_key="eco_mode",
        icon="mdi:leaf",
        entity_category=EntityCategory.CONFIG,
        options=list(ECO_MODE_REVERSE.keys()),
        value_fn=lambda s: s.video_device.eco_mode,
        select_fn=lambda c, opt: c.async_set_eco_mode(opt),
    ),
    DenonX3800HSelectDescription(
        key="dimmer",
        translation_key="dimmer",
        icon="mdi:brightness-6",
        entity_category=EntityCategory.CONFIG,
        options=list(DIMMER_REVERSE.keys()),
        value_fn=lambda s: s.video_device.dimmer,
        select_fn=lambda c, opt: c.async_set_dimmer(opt),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H select entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        DenonX3800HSelect(coordinator, description) for description in SELECT_DESCRIPTIONS
    )


class DenonX3800HSelect(DenonX3800HEntity, SelectEntity):
    """Select entity for Denon AVR-X3800H configuration options."""

    entity_description: DenonX3800HSelectDescription

    def __init__(
        self,
        coordinator: DenonX3800HCoordinator,
        description: DenonX3800HSelectDescription,
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def current_option(self) -> str | None:
        """Return currently selected option."""
        return self.entity_description.value_fn(self.receiver_state)

    async def async_select_option(self, option: str) -> None:
        """Apply the selected option on the receiver."""
        await self.entity_description.select_fn(self.coordinator.client, option)
