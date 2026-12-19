"""Diagnostic sensor platform for Denon AVR/AVC-X3800H audio/video & link telemetry."""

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

    value_fn: Callable[[ReceiverState], str | int | None]


def _telnet_status(state: ReceiverState) -> str:
    """Return Telnet link status string."""
    if not state.telnet_enabled:
        return "disabled"
    return "connected" if state.telnet_connected else "disconnected"


def _hdmi_gaming_features(state: ReceiverState) -> str | None:
    """Return active HDMI 2.1 gaming/VRR features (ALLM, QMS, QFT)."""
    si = state.signal_info
    if si.video_allm is None and si.video_qms is None and si.video_qft is None:
        return None
    active = []
    if si.video_allm:
        active.append("ALLM")
    if si.video_qms:
        active.append("QMS")
    if si.video_qft:
        active.append("QFT")
    return ", ".join(active) if active else "None"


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
        key="audio_active_speakers",
        translation_key="audio_active_speakers",
        icon="mdi:speaker-multiple",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.audio_active_speakers,
    ),
    DenonX3800HSensorDescription(
        key="audio_input_mode",
        translation_key="audio_input_mode",
        icon="mdi:audio-input-stereo-minijack",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.audio_input_mode,
    ),
    DenonX3800HSensorDescription(
        key="dirac_active_name",
        translation_key="dirac_active_name",
        icon="mdi:waveform",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.audio_eq.dirac_active_name,
    ),
    DenonX3800HSensorDescription(
        key="tv_delay_ms",
        translation_key="tv_delay_ms",
        icon="mdi:timer-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: (
            f"{s.audio_eq.tv_delay_ms} ms" if s.audio_eq.tv_delay_ms is not None else None
        ),
    ),
    DenonX3800HSensorDescription(
        key="video_input_resolution",
        translation_key="video_input_resolution",
        icon="mdi:video-high-definition",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.video_input_resolution,
    ),
    DenonX3800HSensorDescription(
        key="video_output_resolution",
        translation_key="video_output_resolution",
        icon="mdi:television",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.video_output_resolution,
    ),
    DenonX3800HSensorDescription(
        key="video_hdr",
        translation_key="video_hdr",
        icon="mdi:hdr",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.video_hdr,
    ),
    DenonX3800HSensorDescription(
        key="video_output_hdr",
        translation_key="video_output_hdr",
        icon="mdi:hdr",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.video_output_hdr,
    ),
    DenonX3800HSensorDescription(
        key="video_color_space",
        translation_key="video_color_space",
        icon="mdi:palette",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.video_color_space,
    ),
    DenonX3800HSensorDescription(
        key="video_pixel_depth",
        translation_key="video_pixel_depth",
        icon="mdi:gradient-horizontal",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.video_pixel_depth,
    ),
    DenonX3800HSensorDescription(
        key="video_frl_rate",
        translation_key="video_frl_rate",
        icon="mdi:speedometer",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.signal_info.video_frl_rate,
    ),
    DenonX3800HSensorDescription(
        key="video_hdmi_gaming_features",
        translation_key="video_hdmi_gaming_features",
        icon="mdi:controller",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_hdmi_gaming_features,
    ),
    DenonX3800HSensorDescription(
        key="telnet_status",
        translation_key="telnet_status",
        icon="mdi:lan-connect",
        device_class=SensorDeviceClass.ENUM,
        options=["connected", "disconnected", "disabled"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_telnet_status,
    ),
    DenonX3800HSensorDescription(
        key="http_api_mode",
        translation_key="http_api_mode",
        icon="mdi:api",
        device_class=SensorDeviceClass.ENUM,
        options=["web_control", "app_command"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: s.http_api_mode,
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
    def native_value(self) -> str | int | None:
        """Return current sensor value."""
        return self.entity_description.value_fn(self.receiver_state)
