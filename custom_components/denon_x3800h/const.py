"""Constants and pure-Telnet protocol mappings for the Denon AVR/AVC-X3800H integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "denon_x3800h"
MANUFACTURER: Final = "Denon"
DEFAULT_MODEL: Final = "AVR-X3800H"
DEFAULT_NAME: Final = "Denon AVR-X3800H"

# Network defaults (Telnet on TCP port 23 + targeted port 11080 helper for non-Telnet settings)
DEFAULT_TELNET_PORT: Final = 23
DEFAULT_WEB_PORT: Final = 11080
DEFAULT_TIMEOUT: Final = 5.0
TELNET_COMMAND_SPACING: Final = 0.06
TELNET_RECONNECT_MIN_DELAY: Final = 2.0
TELNET_RECONNECT_MAX_DELAY: Final = 60.0

# Targeted Web Control endpoints for settings unavailable via Telnet
WEB_SPEAKERS_GET: Final = "/ajax/speakers/get_config"
WEB_SPEAKERS_SET: Final = "/ajax/speakers/set_config"
WEB_AUDIO_GET: Final = "/ajax/audio/get_config"
WEB_AUDIO_SET: Final = "/ajax/audio/set_config"

# Config & option keys
CONF_TELNET_PORT: Final = "telnet_port"
CONF_ZONE2: Final = "zone2"
CONF_ZONE3: Final = "zone3"
CONF_SHOW_ALL_SOURCES: Final = "show_all_sources"

DEFAULT_ZONE2: Final = True
DEFAULT_ZONE3: Final = True
DEFAULT_SHOW_ALL_SOURCES: Final = False

# Volume, trim & speaker distance scaling
DEFAULT_MAX_VOLUME: Final = 98.0
VOLUME_ZERO_DB_RAW: Final = 80.0
TRIM_ZERO_DB_RAW: Final = 50.0
TRIM_MIN_DB: Final = -12.0
TRIM_MAX_DB: Final = 12.0
TRIM_STEP_DB: Final = 0.5
TONE_ZERO_DB_RAW: Final = 50
TONE_MIN_DB: Final = -6
TONE_MAX_DB: Final = 6
DISTANCE_MIN_M: Final = 0.0
DISTANCE_MAX_M: Final = 18.0
DISTANCE_STEP_M: Final = 0.01

# Platforms
PLATFORMS: Final = [
    "media_player",
    "select",
    "switch",
    "number",
    "button",
    "sensor",
]

# Services
SERVICE_SEND_COMMAND: Final = "send_command"
SERVICE_SELECT_QUICK_SELECT: Final = "select_quick_select"
ATTR_COMMAND: Final = "command"
ATTR_QUICK_SELECT: Final = "quick_select"
ATTR_ZONE: Final = "zone"

# Default Denon AVR/AVC-X3800H input sources (Telnet SI code -> default friendly label)
DEFAULT_SOURCES: Final[dict[str, str]] = {
    "SAT/CBL": "CBL/SAT",
    "DVD": "DVD",
    "BD": "Blu-ray",
    "GAME": "Game",
    "GAME1": "Game 1",
    "GAME2": "Game 2",
    "MPLAY": "Media Player",
    "AUX1": "AUX 1",
    "AUX2": "AUX 2",
    "8K": "8K",
    "TV": "TV Audio",
    "PHONO": "Phono",
    "TUNER": "Tuner",
    "CD": "CD",
    "NET": "HEOS Music",
    "BT": "Bluetooth",
    "USB/IPOD": "iPod/USB",
}

# Aliases normalized to canonical Denon Telnet source codes
SOURCE_CODE_ALIASES: Final[dict[str, str]] = {
    "CBL/SAT": "SAT/CBL",
    "SAT/CBL": "SAT/CBL",
    "DVD": "DVD",
    "BD": "BD",
    "BLU-RAY": "BD",
    "BLURAY": "BD",
    "GAME": "GAME",
    "GAME1": "GAME1",
    "GAME 1": "GAME1",
    "GAME2": "GAME2",
    "GAME 2": "GAME2",
    "MPLAY": "MPLAY",
    "MEDIA PLAYER": "MPLAY",
    "AUX1": "AUX1",
    "AUX 1": "AUX1",
    "AUX2": "AUX2",
    "AUX 2": "AUX2",
    "AUX3": "AUX3",
    "AUX 3": "AUX3",
    "AUX4": "AUX4",
    "AUX 4": "AUX4",
    "AUX5": "AUX5",
    "AUX 5": "AUX5",
    "AUX6": "AUX6",
    "AUX 6": "AUX6",
    "AUX7": "AUX7",
    "AUX 7": "AUX7",
    "8K": "8K",
    "TV": "TV",
    "TV AUDIO": "TV",
    "PHONO": "PHONO",
    "TUNER": "TUNER",
    "HD RADIO": "TUNER",
    "CD": "CD",
    "NET": "NET",
    "HEOS": "NET",
    "HEOS MUSIC": "NET",
    "IRADIO": "NET",
    "INTERNET RADIO": "NET",
    "SERVER": "NET",
    "MEDIA SERVER": "NET",
    "ONLINE MUSIC": "NET",
    "SPOTIFY": "NET",
    "BLUETOOTH": "BT",
    "BT": "BT",
    "USB/IPOD": "USB/IPOD",
    "IPOD/USB": "USB/IPOD",
    "USB": "USB/IPOD",
    "SOURCE": "SOURCE",
}

# Sound modes (Telnet MS command value -> display label)
SOUND_MODES: Final[dict[str, str]] = {
    "MOVIE": "Movie",
    "MUSIC": "Music",
    "GAME": "Game",
    "DIRECT": "Direct",
    "PURE DIRECT": "Pure Direct",
    "STEREO": "Stereo",
    "AUTO": "Auto",
    "DOLBY DIGITAL": "Dolby Digital",
    "DTS SURROUND": "DTS Surround",
    "AURO3D": "Auro-3D",
    "AURO2DSURR": "Auro-2D Surround",
    "MCH STEREO": "Multi Ch Stereo",
    "VIRTUAL": "Virtual",
}

SOUND_MODE_LABEL_TO_CODE: Final[dict[str, str]] = {
    label: code for code, label in SOUND_MODES.items()
}

# Speaker Presets (SPPR 1 / SPPR 2)
SPEAKER_PRESET_MAP: Final[dict[str, str]] = {
    "1": "preset_1",
    "2": "preset_2",
}
SPEAKER_PRESET_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in SPEAKER_PRESET_MAP.items()
}

# Audyssey MultEQ XT32 (PSMULTEQ:)
AUDYSSEY_MULTEQ_MAP: Final[dict[str, str]] = {
    "AUDYSSEY": "reference",
    "BYP.LR": "lr_bypass",
    "FLAT": "flat",
    "OFF": "off",
}
AUDYSSEY_MULTEQ_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in AUDYSSEY_MULTEQ_MAP.items()
}

# Dirac Live Filter Slots (PSDIRAC 1/2/3/OFF)
DIRAC_FILTER_MAP: Final[dict[str, str]] = {
    "1": "slot_1",
    "2": "slot_2",
    "3": "slot_3",
    "OFF": "off",
}
DIRAC_FILTER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DIRAC_FILTER_MAP.items()
}

# Audyssey Dynamic Volume (PSDYNVOL OFF/LIT/MED/HEV)
DYNAMIC_VOLUME_MAP: Final[dict[str, str]] = {
    "OFF": "off",
    "LIT": "light",
    "MED": "medium",
    "HEV": "heavy",
}
DYNAMIC_VOLUME_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DYNAMIC_VOLUME_MAP.items()
}

# Audyssey Reference Level Offset (PSREFLEV 0/5/10/15)
REF_LEVEL_OFFSET_MAP: Final[dict[str, str]] = {
    "0": "0_db",
    "5": "5_db",
    "10": "10_db",
    "15": "15_db",
}
REF_LEVEL_OFFSET_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in REF_LEVEL_OFFSET_MAP.items()
}

# HDMI Monitor Output (VSMONIAUTO / VSMONI1 / VSMONI2)
HDMI_OUTPUT_MAP: Final[dict[str, str]] = {
    "AUTO": "auto",
    "1": "monitor_1",
    "2": "monitor_2",
}
HDMI_OUTPUT_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in HDMI_OUTPUT_MAP.items()
}

# Video Processing Mode (VSVPMAUTO / VSVPMGAME / VSVPMMOVI / VSVPMBYP)
VIDEO_MODE_MAP: Final[dict[str, str]] = {
    "AUTO": "auto",
    "GAME": "game",
    "MOVI": "movie",
    "BYP": "bypass",
}
VIDEO_MODE_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in VIDEO_MODE_MAP.items()
}

# HDMI Audio Output (VSAUDIO AMP / VSAUDIO TV)
HDMI_AUDIO_OUT_MAP: Final[dict[str, str]] = {
    "AMP": "avr",
    "TV": "tv",
}
HDMI_AUDIO_OUT_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in HDMI_AUDIO_OUT_MAP.items()
}

# Bluetooth Transmitter Mode (BTTX OFF / BTTX SP / BTTX BT)
BT_TRANSMITTER_MAP: Final[dict[str, str]] = {
    "OFF": "off",
    "SP": "bluetooth_and_speakers",
    "BT": "bluetooth_only",
}
BT_TRANSMITTER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in BT_TRANSMITTER_MAP.items()
}

# Eco Mode (ECOON / ECOAUTO / ECOOFF)
ECO_MODE_MAP: Final[dict[str, str]] = {
    "ON": "on",
    "AUTO": "auto",
    "OFF": "off",
}
ECO_MODE_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in ECO_MODE_MAP.items()
}

# Display Dimmer (DIM BRI / DIM DIM / DIM DAR / DIM OFF)
DIMMER_MAP: Final[dict[str, str]] = {
    "BRI": "bright",
    "DIM": "dim",
    "DAR": "dark",
    "OFF": "off",
}
DIMMER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DIMMER_MAP.items()
}

# Auto Standby (STBY15M / STBY30M / STBY60M / STBYOFF)
AUTO_STANDBY_MAP: Final[dict[str, str]] = {
    "15M": "15_min",
    "30M": "30_min",
    "60M": "60_min",
    "OFF": "off",
}
AUTO_STANDBY_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in AUTO_STANDBY_MAP.items()
}

# Dialogue Enhancer (PSDEH OFF / LOW / MED / HIGH)
DIALOGUE_ENHANCER_MAP: Final[dict[str, str]] = {
    "OFF": "off",
    "LOW": "low",
    "MED": "medium",
    "HIGH": "high",
}
DIALOGUE_ENHANCER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DIALOGUE_ENHANCER_MAP.items()
}

# Compressed Audio Restorer (PSRSTR OFF / LOW / MED / HI)
RESTORER_MAP: Final[dict[str, str]] = {
    "OFF": "off",
    "LOW": "low",
    "MED": "medium",
    "HI": "high",
}
RESTORER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in RESTORER_MAP.items()
}

# Subwoofer Output Mode (Web Control speakers?type=16: 1=LFE, 2=LFE+Main)
SUBWOOFER_OUTPUT_MAP: Final[dict[str, str]] = {
    "1": "lfe",
    "2": "lfe_main",
}
SUBWOOFER_OUTPUT_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in SUBWOOFER_OUTPUT_MAP.items()
}

# Low Pass Filter for LFE (Web Control speakers?type=17: crossover frequency in Hz)
LPF_FOR_LFE_MAP: Final[dict[str, str]] = {
    "70": "70_hz",
    "80": "80_hz",
    "90": "90_hz",
    "100": "100_hz",
    "110": "110_hz",
    "120": "120_hz",
    "150": "150_hz",
    "180": "180_hz",
    "200": "200_hz",
    "250": "250_hz",
}
LPF_FOR_LFE_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in LPF_FOR_LFE_MAP.items()
}

# Audyssey Surround Level Compensation (Web Control audio?type=9: 1=Heavy, 2=Medium, 3=Light, 4=Off)
SURROUND_LEVEL_COMPENSATION_MAP: Final[dict[str, str]] = {
    "1": "heavy",
    "2": "medium",
    "3": "light",
    "4": "off",
}
SURROUND_LEVEL_COMPENSATION_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in SURROUND_LEVEL_COMPENSATION_MAP.items()
}

# Channel volume prefixes for the 4 independent subwoofers on AVR/AVC-X3800H
SUBWOOFER_CHANNELS: Final[dict[int, str]] = {
    1: "SW",
    2: "SW2",
    3: "SW3",
    4: "SW4",
}

# Telnet Channel Volume (CV<code>) mapping: logical channel key -> Denon CV code
SPEAKER_LEVEL_CV_MAP: Final[dict[str, str]] = {
    "front_left": "FL",
    "front_right": "FR",
    "center": "C",
    "surround_left": "SL",
    "surround_right": "SR",
    "front_dolby_left": "FDL",
    "front_dolby_right": "FDR",
    "surround_back_left": "SBL",
    "surround_back_right": "SBR",
    "front_height_left": "FHL",
    "front_height_right": "FHR",
    "top_front_left": "TFL",
    "top_front_right": "TFR",
    "top_middle_left": "TML",
    "top_middle_right": "TMR",
    "top_rear_left": "TRL",
    "top_rear_right": "TRR",
    "rear_height_left": "RHL",
    "rear_height_right": "RHR",
}
SPEAKER_LEVEL_CV_REVERSE: Final[dict[str, str]] = {
    code: key for key, code in SPEAKER_LEVEL_CV_MAP.items()
}

# Web Control Speaker Distances (/ajax/speakers/{get,set}_config?type=4) index map
# Matches the AVR-X3800H official <Distances><List><Speaker index="N"> table.
SPEAKER_DISTANCE_INDEX_MAP: Final[dict[str, str]] = {
    "front_left": "0",
    "front_right": "1",
    "center": "2",
    "subwoofer_1": "3",
    "subwoofer_2": "4",
    "subwoofer_3": "5",
    "subwoofer_4": "6",
    "surround_left": "7",
    "surround_right": "8",
    "surround_back_left": "9",
    "surround_back_right": "10",
    "front_height_left": "14",
    "front_height_right": "15",
    "front_dolby_left": "16",
    "front_dolby_right": "17",
    "top_front_left": "18",
    "top_front_right": "19",
    "top_middle_left": "20",
    "top_middle_right": "21",
    "top_rear_left": "24",
    "top_rear_right": "25",
    "rear_height_left": "28",
    "rear_height_right": "29",
}
SPEAKER_DISTANCE_INDEX_REVERSE: Final[dict[str, str]] = {
    idx: key for key, idx in SPEAKER_DISTANCE_INDEX_MAP.items()
}

# Telnet initial status queries issued after connecting (and on Refresh State)
TELNET_INIT_QUERIES: Final[tuple[str, ...]] = (
    "PW?",
    "ZM?",
    "MV?",
    "MU?",
    "SI?",
    "MS?",
    "SLP?",
    "Z2?",
    "Z2MU?",
    "Z2SLP?",
    "Z3?",
    "Z3MU?",
    "Z3SLP?",
    "SSFUN ?",
    "SSSOD ?",
    "SPPR ?",
    "PSMULTEQ: ?",
    "PSDIRAC ?",
    "PSDYNEQ ?",
    "PSDYNVOL ?",
    "PSREFLEV ?",
    "PSLFC ?",
    "PSCNTAMT ?",
    "PSCINEMA EQ. ?",
    "PSLOM ?",
    "PSSPV ?",
    "PSTONE CTRL ?",
    "PSBAS ?",
    "PSTRE ?",
    "PSDEH ?",
    "PSDIL ?",
    "PSRSTR ?",
    "PSDELAY ?",
    "PSSWR ?",
    "PSSWL ?",
    "CV?",
    "MNZST ?",
    "VSMONI ?",
    "VSVPM ?",
    "VSAUDIO ?",
    "BTTX ?",
    "ECO?",
    "DIM ?",
    "STBY?",
    "SSINFAISFOR ?",
    "SSINFAISFSV ?",
    "SSINFAISSIG ?",
)
