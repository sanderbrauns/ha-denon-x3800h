"""Select platform for Denon AVR/AVC-X3800H (pure Telnet controls & settings)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import DenonX3800HConfigEntry
from .api import DenonX3800HClient
from .const import (
    AUDYSSEY_MULTEQ_REVERSE,
    AUTO_STANDBY_REVERSE,
    BT_TRANSMITTER_REVERSE,
    DIALOGUE_ENHANCER_REVERSE,
    DIMMER_REVERSE,
    DIRAC_FILTER_REVERSE,
    DYNAMIC_VOLUME_REVERSE,
    ECO_MODE_REVERSE,
    HDMI_AUDIO_OUT_REVERSE,
    HDMI_OUTPUT_REVERSE,
    LPF_FOR_LFE_REVERSE,
    REF_LEVEL_OFFSET_REVERSE,
    RESTORER_REVERSE,
    SOUND_MODE_LABEL_TO_CODE,
    SOUND_MODES,
    SPEAKER_PRESET_REVERSE,
    SUBWOOFER_OUTPUT_REVERSE,
    SURROUND_LEVEL_COMPENSATION_REVERSE,
    VIDEO_MODE_REVERSE,
)
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity
from .state import ReceiverState


@dataclass(frozen=True, kw_only=True)
class DenonX3800HSelectDescription(SelectEntityDescription):
    """Describes a Denon AVR-X3800H Telnet select entity."""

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
        key="surround_level_compensation",
        translation_key="surround_level_compensation",
        icon="mdi:surround-sound",
        entity_category=EntityCategory.CONFIG,
        options=list(SURROUND_LEVEL_COMPENSATION_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.surround_level_compensation,
        select_fn=lambda c, opt: c.async_set_surround_level_compensation(opt),
    ),
    DenonX3800HSelectDescription(
        key="subwoofer_output",
        translation_key="subwoofer_output",
        icon="mdi:speaker-wireless",
        entity_category=EntityCategory.CONFIG,
        options=list(SUBWOOFER_OUTPUT_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.subwoofer_output,
        select_fn=lambda c, opt: c.async_set_subwoofer_output(opt),
    ),
    DenonX3800HSelectDescription(
        key="lpf_for_lfe",
        translation_key="lpf_for_lfe",
        icon="mdi:sine-wave",
        entity_category=EntityCategory.CONFIG,
        options=list(LPF_FOR_LFE_REVERSE.keys()),
        value_fn=lambda s: s.audio_eq.lpf_for_lfe,
        select_fn=lambda c, opt: c.async_set_lpf_for_lfe(opt),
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
        key="video_mode",
        translation_key="video_mode",
        icon="mdi:television-play",
        entity_category=EntityCategory.CONFIG,
        options=list(VIDEO_MODE_REVERSE.keys()),
        value_fn=lambda s: s.video_device.video_mode,
        select_fn=lambda c, opt: c.async_set_video_mode(opt),
    ),
    DenonX3800HSelectDescription(
        key="hdmi_audio_out",
        translation_key="hdmi_audio_out",
        icon="mdi:audio-video",
        entity_category=EntityCategory.CONFIG,
        options=list(HDMI_AUDIO_OUT_REVERSE.keys()),
        value_fn=lambda s: s.video_device.hdmi_audio_out,
        select_fn=lambda c, opt: c.async_set_hdmi_audio_out(opt),
    ),
    DenonX3800HSelectDescription(
        key="bt_transmitter_mode",
        translation_key="bt_transmitter_mode",
        icon="mdi:bluetooth-audio",
        entity_category=EntityCategory.CONFIG,
        options=list(BT_TRANSMITTER_REVERSE.keys()),
        value_fn=lambda s: s.video_device.bt_transmitter_mode,
        select_fn=lambda c, opt: c.async_set_bt_transmitter_mode(opt),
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
    DenonX3800HSelectDescription(
        key="auto_standby",
        translation_key="auto_standby",
        icon="mdi:timer-off-outline",
        entity_category=EntityCategory.CONFIG,
        options=list(AUTO_STANDBY_REVERSE.keys()),
        value_fn=lambda s: s.video_device.auto_standby,
        select_fn=lambda c, opt: c.async_set_auto_standby(opt),
    ),
)

_ZONE_INPUT_TRANSLATION_KEYS = {
    1: "input_source",
    2: "zone_2_input_source",
    3: "zone_3_input_source",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H select entities."""
    coordinator = entry.runtime_data
    entities: list[SelectEntity] = [
        DenonX3800HInputSourceSelect(coordinator, zone=1),
        DenonX3800HSoundModeSelect(coordinator),
    ]
    if coordinator.zone2_enabled:
        entities.append(DenonX3800HInputSourceSelect(coordinator, zone=2))
    if coordinator.zone3_enabled:
        entities.append(DenonX3800HInputSourceSelect(coordinator, zone=3))
    entities.extend(
        DenonX3800HSelect(coordinator, description) for description in SELECT_DESCRIPTIONS
    )
    async_add_entities(entities)


class DenonX3800HInputSourceSelect(DenonX3800HEntity, SelectEntity):
    """Dedicated Input Source dropdown control for Main Zone, Zone 2, and Zone 3."""

    _attr_icon = "mdi:import"

    def __init__(self, coordinator: DenonX3800HCoordinator, zone: int) -> None:
        """Initialize the input source select entity."""
        key = _ZONE_INPUT_TRANSLATION_KEYS[zone]
        super().__init__(coordinator, key)
        self._zone = zone
        self._attr_translation_key = key

    @property
    def options(self) -> list[str]:
        """Return available input source display labels."""
        labels = list(self.receiver_state.available_sources(zone=self._zone).values())
        current = self.current_option
        if current and current not in labels:
            labels.append(current)
        return list(dict.fromkeys(labels))

    @property
    def current_option(self) -> str | None:
        """Return the currently active input source label."""
        return self.receiver_state.zone_source_label(self._zone)

    async def async_select_option(self, option: str) -> None:
        """Switch the zone to the selected input source."""
        code = self.receiver_state.source_code_for_label(option) or option
        await self.coordinator.client.async_select_source(self._zone, code)


class DenonX3800HSoundModeSelect(DenonX3800HEntity, SelectEntity):
    """Dedicated Sound Mode dropdown control for Main Zone."""

    _attr_icon = "mdi:surround-sound"
    _attr_translation_key = "sound_mode"

    def __init__(self, coordinator: DenonX3800HCoordinator) -> None:
        """Initialize the sound mode select entity."""
        super().__init__(coordinator, "sound_mode")

    @property
    def options(self) -> list[str]:
        """Return supported sound modes plus current decoder mode if custom."""
        modes = list(SOUND_MODES.values())
        current = self.current_option
        if current and current not in modes:
            modes.append(current)
        return list(dict.fromkeys(modes))

    @property
    def current_option(self) -> str | None:
        """Return the currently active sound mode."""
        return self.receiver_state.zones[1].sound_mode

    async def async_select_option(self, option: str) -> None:
        """Select a sound mode on Main Zone."""
        code = SOUND_MODE_LABEL_TO_CODE.get(option, option)
        await self.coordinator.client.async_select_sound_mode(code)


class DenonX3800HSelect(DenonX3800HEntity, SelectEntity, RestoreEntity):
    """Select entity for Denon AVR-X3800H Telnet/Web configuration options."""

    entity_description: DenonX3800HSelectDescription

    def __init__(
        self,
        coordinator: DenonX3800HCoordinator,
        description: DenonX3800HSelectDescription,
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._restored_option: str | None = None

    async def async_added_to_hass(self) -> None:
        """Restore last known option across restarts when AVR doesn't report one."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if (
            last_state is not None
            and last_state.state in (self.entity_description.options or ())
        ):
            self._restored_option = last_state.state

    @property
    def current_option(self) -> str | None:
        """Return currently selected option (live AVR state preferred over restored state)."""
        live = self.entity_description.value_fn(self.receiver_state)
        if live is not None:
            return live
        return self._restored_option

    async def async_select_option(self, option: str) -> None:
        """Apply the selected option on the receiver."""
        await self.entity_description.select_fn(self.coordinator.client, option)
        self._restored_option = option
