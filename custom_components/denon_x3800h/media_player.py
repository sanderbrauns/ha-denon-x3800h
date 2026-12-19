"""Media player platform for Denon AVR/AVC-X3800H (Main Zone, Zone 2, Zone 3)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DenonX3800HConfigEntry
from .const import SOUND_MODE_LABEL_TO_CODE, SOUND_MODES
from .coordinator import DenonX3800HCoordinator
from .entity import DenonX3800HEntity

MAIN_ZONE_FEATURES = (
    MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.SELECT_SOURCE
    | MediaPlayerEntityFeature.SELECT_SOUND_MODE
)

SECONDARY_ZONE_FEATURES = (
    MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.SELECT_SOURCE
)

_ZONE_TRANSLATION_KEYS = {
    1: "main_zone",
    2: "zone_2",
    3: "zone_3",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DenonX3800HConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Denon AVR-X3800H media player entities."""
    coordinator = entry.runtime_data
    entities: list[DenonX3800HMediaPlayer] = [DenonX3800HMediaPlayer(coordinator, zone=1)]
    if coordinator.zone2_enabled:
        entities.append(DenonX3800HMediaPlayer(coordinator, zone=2))
    if coordinator.zone3_enabled:
        entities.append(DenonX3800HMediaPlayer(coordinator, zone=3))
    async_add_entities(entities)


class DenonX3800HMediaPlayer(DenonX3800HEntity, MediaPlayerEntity):
    """Media player entity representing a zone on the Denon AVR/AVC-X3800H."""

    _attr_device_class = MediaPlayerDeviceClass.RECEIVER

    def __init__(self, coordinator: DenonX3800HCoordinator, zone: int) -> None:
        """Initialize the zone media player."""
        super().__init__(coordinator, f"zone_{zone}")
        self._zone = zone
        self._attr_translation_key = _ZONE_TRANSLATION_KEYS[zone]
        self._attr_supported_features = (
            MAIN_ZONE_FEATURES if zone == 1 else SECONDARY_ZONE_FEATURES
        )

    @property
    def state(self) -> MediaPlayerState | None:
        """Return current zone power state."""
        power = self.receiver_state.zones[self._zone].power
        if power is True:
            return MediaPlayerState.ON
        if power is False:
            return MediaPlayerState.OFF
        return None

    @property
    def volume_level(self) -> float | None:
        """Return zone volume in 0.0..1.0 scale."""
        return self.receiver_state.zones[self._zone].volume_level

    @property
    def is_volume_muted(self) -> bool | None:
        """Return True if zone is muted."""
        return self.receiver_state.zones[self._zone].muted

    @property
    def source(self) -> str | None:
        """Return current input source display label."""
        return self.receiver_state.zone_source_label(self._zone)

    @property
    def source_list(self) -> list[str]:
        """Return active input source display labels for this zone."""
        labels = list(self.receiver_state.available_sources(zone=self._zone).values())
        return list(dict.fromkeys(labels))

    @property
    def sound_mode(self) -> str | None:
        """Return active sound mode (Main Zone only)."""
        if self._zone != 1:
            return None
        return self.receiver_state.zones[1].sound_mode

    @property
    def sound_mode_list(self) -> list[str] | None:
        """Return supported sound mode labels (Main Zone only)."""
        if self._zone != 1:
            return None
        web_modes = self.receiver_state.zones[1].web_sound_modes
        modes = list(web_modes.values()) if web_modes else list(SOUND_MODES.values())
        current = self.sound_mode
        if current and current not in modes:
            modes.append(current)
        return list(dict.fromkeys(modes))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose additional Denon X3800H details as attributes."""
        zone = self.receiver_state.zones[self._zone]
        attrs: dict[str, Any] = {
            "zone": self._zone,
            "volume_db": zone.volume_db,
            "volume_raw": zone.volume_raw,
            "max_volume_raw": zone.max_volume_raw,
            "source_code": zone.source_code,
            "source_index": zone.source_index,
            "sleep_timer_min": zone.sleep_timer_min,
        }
        if self._zone == 1:
            sig = self.receiver_state.signal_info
            attrs["audio_format"] = sig.audio_format
            attrs["audio_sample_rate"] = sig.audio_sample_rate
            attrs["audio_active_speakers"] = sig.audio_active_speakers
            attrs["video_input_resolution"] = sig.video_input_resolution
            attrs["video_output_resolution"] = sig.video_output_resolution
            attrs["video_hdr"] = sig.video_hdr
            attrs["speaker_preset"] = self.receiver_state.audio_eq.speaker_preset
        return attrs

    async def async_turn_on(self) -> None:
        """Turn the zone on."""
        await self.coordinator.client.async_set_zone_power(self._zone, True)

    async def async_turn_off(self) -> None:
        """Turn the zone off."""
        await self.coordinator.client.async_set_zone_power(self._zone, False)

    async def async_set_volume_level(self, volume: float) -> None:
        """Set zone volume (0.0..1.0)."""
        await self.coordinator.client.async_set_zone_volume(self._zone, volume)

    async def async_volume_up(self) -> None:
        """Step zone volume up."""
        await self.coordinator.client.async_volume_up(self._zone)

    async def async_volume_down(self) -> None:
        """Step zone volume down."""
        await self.coordinator.client.async_volume_down(self._zone)

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute or unmute the zone."""
        await self.coordinator.client.async_set_zone_mute(self._zone, mute)

    async def async_select_source(self, source: str) -> None:
        """Select input source by Web Control label/index or Telnet code."""
        if self.receiver_state.web_source_index_for_label(self._zone, source) is not None:
            await self.coordinator.client.async_select_source(self._zone, source)
            return
        code = self.receiver_state.source_code_for_label(source) or source
        await self.coordinator.client.async_select_source(self._zone, code)

    async def async_select_sound_mode(self, sound_mode: str) -> None:
        """Select surround / sound mode (Main Zone only)."""
        if self._zone != 1:
            return
        if self.receiver_state.zones[1].web_sound_modes:
            await self.coordinator.client.async_select_sound_mode(sound_mode)
            return
        code = SOUND_MODE_LABEL_TO_CODE.get(sound_mode, sound_mode)
        await self.coordinator.client.async_select_sound_mode(code)
