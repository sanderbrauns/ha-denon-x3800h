"""State models and value conversion helpers for the Denon AVR/AVC-X3800H."""

from __future__ import annotations

from dataclasses import dataclass, field

from .const import (
    DEFAULT_MAX_VOLUME,
    DEFAULT_MODEL,
    DEFAULT_NAME,
    DEFAULT_SOURCES,
    TRIM_MAX_DB,
    TRIM_MIN_DB,
    TRIM_ZERO_DB_RAW,
    VOLUME_ZERO_DB_RAW,
)


def decode_denon_volume(raw_value: str) -> float | None:
    """Decode a Denon volume string (e.g. '45' -> 45.0, '455' -> 45.5, '-35.5' -> 44.5)."""
    cleaned = raw_value.strip()
    if not cleaned or cleaned in ("--", "---", "OFF"):
        return None
    if not cleaned.isdigit():
        try:
            num_val = float(cleaned)
        except ValueError:
            return None
        if num_val > 18.0 and not cleaned.startswith(("+", "-")):
            return max(0.0, min(DEFAULT_MAX_VOLUME, round(num_val * 2) / 2))
        return max(0.0, min(DEFAULT_MAX_VOLUME, round((num_val + VOLUME_ZERO_DB_RAW) * 2) / 2))
    if len(cleaned) == 3:
        return int(cleaned) / 10.0
    if len(cleaned) <= 2:
        return float(int(cleaned))
    return None


def encode_denon_volume(raw_volume: float, *, allow_half_step: bool = True) -> str:
    """Encode a 0.0..98.0 volume into a Denon Telnet parameter ('45' or '455')."""
    clamped = max(0.0, min(DEFAULT_MAX_VOLUME, raw_volume))
    if allow_half_step:
        rounded = round(clamped * 2) / 2
    else:
        rounded = float(round(clamped))
    whole = int(rounded)
    if allow_half_step and abs(rounded - whole - 0.5) < 1e-6:
        return f"{whole:02d}5"
    return f"{whole:02d}"


def decode_denon_trim_db(raw_value: str) -> float | None:
    """Decode a Denon Telnet channel/subwoofer trim string into dB (-12.0..+12.0)."""
    cleaned = raw_value.strip()
    if not cleaned or cleaned in ("00", "OFF", "--", "---"):
        return None
    if not cleaned.isdigit():
        try:
            db_val = float(cleaned)
        except ValueError:
            return None
        return max(TRIM_MIN_DB, min(TRIM_MAX_DB, round(db_val * 2) / 2))
    if len(cleaned) == 3:
        raw = int(cleaned) / 10.0
    elif len(cleaned) <= 2:
        raw = float(int(cleaned))
    else:
        return None
    db_val = round((raw - TRIM_ZERO_DB_RAW) * 2) / 2
    if db_val < TRIM_MIN_DB - 0.5 or db_val > TRIM_MAX_DB + 0.5:
        return None
    return max(TRIM_MIN_DB, min(TRIM_MAX_DB, db_val))


def encode_denon_trim_db(db_value: float) -> str:
    """Encode a dB trim (-12.0..+12.0) into a Denon Telnet parameter ('50' or '505')."""
    clamped = max(TRIM_MIN_DB, min(TRIM_MAX_DB, db_value))
    rounded = round(clamped * 2) / 2
    raw = TRIM_ZERO_DB_RAW + rounded
    whole = int(raw)
    if abs(raw - whole - 0.5) < 1e-6:
        return f"{whole:02d}5"
    return f"{whole:02d}"


@dataclass
class ZoneState:
    """State for a single Denon AVR zone (Main=1, Zone 2=2, Zone 3=3)."""

    zone: int
    name: str | None = None
    power: bool | None = None
    volume_raw: float | None = None
    max_volume_raw: float = DEFAULT_MAX_VOLUME
    muted: bool | None = None
    source_code: str | None = None
    source_index: str | None = None
    sound_mode: str | None = None
    sleep_timer_min: int | None = None
    # Web Control per-zone source list: index -> display name (e.g. "1" -> "Living Room TV")
    web_sources: dict[str, str] = field(default_factory=dict)
    # Web Control live sound modes for Main Zone: index -> label
    web_sound_modes: dict[str, str] = field(default_factory=dict)

    @property
    def volume_level(self) -> float | None:
        """Return volume normalized to Home Assistant's 0.0..1.0 scale."""
        if self.volume_raw is None:
            return None
        max_vol = self.max_volume_raw if self.max_volume_raw > 0 else DEFAULT_MAX_VOLUME
        return max(0.0, min(1.0, round(self.volume_raw / max_vol, 4)))

    @property
    def volume_db(self) -> float | None:
        """Return volume in dB relative to reference level (80 = 0.0 dB)."""
        if self.volume_raw is None:
            return None
        return round(self.volume_raw - VOLUME_ZERO_DB_RAW, 1)


@dataclass
class AudioEqState:
    """Audio processing, Audyssey/Dirac room EQ, tone, tactile transducer, and 4x subs."""

    speaker_preset: str | None = None
    audyssey_multeq: str | None = None
    dirac_filter: str | None = None
    dirac_slot_names: dict[str, str] = field(default_factory=dict)
    dirac_active_name: str | None = None
    dynamic_eq: bool | None = None
    dynamic_volume: str | None = None
    ref_level_offset: str | None = None
    audyssey_lfc: bool | None = None
    audyssey_lfc_containment: int | None = None
    cinema_eq: bool | None = None
    loudness_management: bool | None = None
    speaker_virtualizer: bool | None = None
    dialogue_enhancer: str | None = None
    dialog_level_adjust: bool | None = None
    dialog_level_db: float | None = None
    audio_restorer: str | None = None
    tone_control: bool | None = None
    bass_db: float | None = None
    treble_db: float | None = None
    balance: int | None = None
    audio_delay_ms: int | None = None
    auto_lip_sync: bool | None = None
    tv_delay_ms: int | None = None
    tactile_transducer: bool | None = None
    tactile_transducer_level_db: float | None = None
    all_zone_stereo: bool | None = None
    bluetooth_transmitter_output: str | None = None
    bluetooth_transmitter_level_db: float | None = None
    channel_level_monitoring: bool | None = None
    center_level_db: float | None = None
    subwoofer_level_adjust: bool | None = None
    subwoofer_global_level_db: float | None = None
    subwoofer_levels_db: dict[int, float | None] = field(
        default_factory=lambda: {1: None, 2: None, 3: None, 4: None}
    )


@dataclass
class VideoDeviceState:
    """Video output, HDMI setup, and hardware utility settings."""

    hdmi_output: str | None = None
    video_mode: str | None = None
    hdmi_upscaler: bool | None = None
    hdmi_passthrough: bool | None = None
    hdmi_control: bool | None = None
    hdmi_arc: bool | None = None
    eco_mode: str | None = None
    dimmer: str | None = None
    auto_standby_main: str | None = None
    setup_lock: bool | None = None


@dataclass
class SignalInfoState:
    """Diagnostic audio and video signal telemetry."""

    audio_format: str | None = None
    audio_sample_rate: str | None = None
    audio_input_signal: str | None = None
    audio_active_speakers: str | None = None
    audio_input_mode: str | None = None
    video_input_resolution: str | None = None
    video_output_resolution: str | None = None
    video_hdr: str | None = None
    video_output_hdr: str | None = None
    video_color_space: str | None = None
    video_pixel_depth: str | None = None
    video_frl_rate: str | None = None
    video_allm: bool | None = None
    video_qms: bool | None = None
    video_qft: bool | None = None


@dataclass
class DeviceMetadata:
    """Static / semi-static AVR identification."""

    friendly_name: str = DEFAULT_NAME
    model_name: str = DEFAULT_MODEL
    mac_address: str | None = None
    serial_number: str | None = None
    firmware_version: str | None = None


@dataclass
class ReceiverState:
    """Complete live state of the Denon AVR/AVC-X3800H."""

    system_power: bool | None = None
    zones: dict[int, ZoneState] = field(
        default_factory=lambda: {
            1: ZoneState(zone=1),
            2: ZoneState(zone=2),
            3: ZoneState(zone=3),
        }
    )
    audio_eq: AudioEqState = field(default_factory=AudioEqState)
    video_device: VideoDeviceState = field(default_factory=VideoDeviceState)
    signal_info: SignalInfoState = field(default_factory=SignalInfoState)
    device: DeviceMetadata = field(default_factory=DeviceMetadata)
    sources: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_SOURCES))
    deleted_sources: set[str] = field(default_factory=set)
    show_all_sources: bool = False
    telnet_enabled: bool = True
    telnet_connected: bool = False
    http_api_mode: str = "web_control"
    last_telnet_event: str | None = None

    def available_sources(self, *, zone: int | None = None) -> dict[str, str]:
        """Return active input sources mapping key -> display label.

        When Web Control (`globals?type=7`) has populated a zone's authoritative
        source list (including custom names like 'Living Room TV'), prefer it directly.
        Otherwise fall back to Telnet / AppCommand `sources`.
        """
        if zone in self.zones and self.zones[zone].web_sources:
            result = dict(self.zones[zone].web_sources)
            # Ensure current source label is present if known
            cur_idx = self.zones[zone].source_index
            if cur_idx and cur_idx not in result and self.zones[zone].source_code:
                result[cur_idx] = self.source_label(self.zones[zone].source_code) or cur_idx
            return result

        active_codes = {
            z.source_code
            for z_id, z in self.zones.items()
            if z.source_code and (zone is None or z_id == zone)
        }
        result: dict[str, str] = {}
        for code, label in self.sources.items():
            if self.show_all_sources or code not in self.deleted_sources or code in active_codes:
                result[code] = label
        for code in active_codes:
            if code not in result:
                result[code] = self.sources.get(code, code)
        if zone in (2, 3) and "SOURCE" not in result:
            result["SOURCE"] = "Main Zone Source"
        return result

    def zone_source_label(self, zone_num: int) -> str | None:
        """Return the current input source display label for a specific zone."""
        zone = self.zones[zone_num]
        if zone.web_sources and zone.source_index and zone.source_index in zone.web_sources:
            return zone.web_sources[zone.source_index]
        return self.source_label(zone.source_code)

    def source_label(self, source_code: str | None) -> str | None:
        """Return display label for a protocol source code."""
        if not source_code:
            return None
        if source_code == "SOURCE":
            return self.sources.get("SOURCE", "Main Zone Source")
        return self.sources.get(source_code, source_code)

    def web_source_index_for_label(self, zone_num: int, label: str) -> str | None:
        """Resolve a display label to a Web Control source index for the given zone."""
        web_sources = self.zones[zone_num].web_sources
        if not web_sources:
            return None
        if label in web_sources:
            return label
        target = label.strip().lower()
        for idx, name in web_sources.items():
            if name.strip().lower() == target:
                return idx
        return None

    def source_code_for_label(self, label: str) -> str | None:
        """Resolve a user-facing source label (or raw code) to a protocol source code."""
        if label in self.sources:
            return label
        target = label.strip().lower()
        if target in ("source", "main zone source"):
            return "SOURCE"
        for code, name in self.sources.items():
            if name.strip().lower() == target:
                return code
        return None
