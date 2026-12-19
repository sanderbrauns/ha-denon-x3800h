"""Constants and protocol mappings for the Denon AVR-X3800H integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "denon_x3800h"
MANUFACTURER: Final = "Denon"
DEFAULT_MODEL: Final = "AVR-X3800H"
DEFAULT_NAME: Final = "Denon AVR-X3800H"

# Network defaults
DEFAULT_HTTP_PORT: Final = 8080
DEFAULT_TELNET_PORT: Final = 23
DEFAULT_USE_TELNET: Final = True
DEFAULT_SCAN_INTERVAL: Final = 60
DEFAULT_POLL_INTERVAL_NO_TELNET: Final = 15
DEFAULT_TIMEOUT: Final = 8.0
TELNET_COMMAND_SPACING: Final = 0.06
TELNET_RECONNECT_MIN_DELAY: Final = 2.0
TELNET_RECONNECT_MAX_DELAY: Final = 60.0

# Config & option keys
CONF_HTTP_PORT: Final = "http_port"
CONF_TELNET_PORT: Final = "telnet_port"
CONF_USE_TELNET: Final = "use_telnet"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_ZONE2: Final = "zone2"
CONF_ZONE3: Final = "zone3"
CONF_USE_HTTPS: Final = "use_https"
CONF_SHOW_ALL_SOURCES: Final = "show_all_sources"

DEFAULT_ZONE2: Final = True
DEFAULT_ZONE3: Final = True
DEFAULT_USE_HTTPS: Final = False
DEFAULT_SHOW_ALL_SOURCES: Final = False

# HTTP endpoints on Denon AVR-X3800H (HEOS-era AVR, port 8080)
URL_APP_COMMAND: Final = "/goform/AppCommand.xml"
URL_APP_COMMAND_0300: Final = "/goform/AppCommand0300.xml"
URL_DIRECT_COMMAND: Final = "/goform/formiPhoneAppDirect.xml"
URL_DEVICE_INFO: Final = "/goform/Deviceinfo.xml"
URL_MAIN_ZONE_STATUS: Final = "/goform/formMainZone_MainZoneXmlStatus.xml"

# Volume & trim scaling
DEFAULT_MAX_VOLUME: Final = 98.0
VOLUME_ZERO_DB_RAW: Final = 80.0
TRIM_ZERO_DB_RAW: Final = 50.0
TRIM_MIN_DB: Final = -12.0
TRIM_MAX_DB: Final = 12.0
TRIM_STEP_DB: Final = 0.5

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

# Default Denon AVR-X3800H input sources (protocol code -> default friendly label)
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

# Mapping between AppCommand XML source names (normalized uppercase) and Telnet SI/Z2/Z3 codes
APP_SOURCE_TO_TELNET: Final[dict[str, str]] = {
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

# Speaker Presets (X3800H supports Preset 1 and Preset 2)
SPEAKER_PRESET_MAP: Final[dict[str, str]] = {
    "1": "preset_1",
    "2": "preset_2",
}
SPEAKER_PRESET_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in SPEAKER_PRESET_MAP.items()
}

# Audyssey MultEQ XT32
AUDYSSEY_MULTEQ_MAP: Final[dict[str, str]] = {
    "AUDYSSEY": "reference",
    "BYP.LR": "lr_bypass",
    "FLAT": "flat",
    "OFF": "off",
}
AUDYSSEY_MULTEQ_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in AUDYSSEY_MULTEQ_MAP.items()
}

# Dirac Live Filter Slots (X3800H supports 3 Dirac slots + Off)
DIRAC_FILTER_MAP: Final[dict[str, str]] = {
    "1": "slot_1",
    "2": "slot_2",
    "3": "slot_3",
    "OFF": "off",
}
DIRAC_FILTER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DIRAC_FILTER_MAP.items()
}

# Audyssey Dynamic Volume
DYNAMIC_VOLUME_MAP: Final[dict[str, str]] = {
    "OFF": "off",
    "LIT": "light",
    "MED": "medium",
    "HEV": "heavy",
}
DYNAMIC_VOLUME_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DYNAMIC_VOLUME_MAP.items()
}

# Audyssey Reference Level Offset
REF_LEVEL_OFFSET_MAP: Final[dict[str, str]] = {
    "0": "0_db",
    "5": "5_db",
    "10": "10_db",
    "15": "15_db",
}
REF_LEVEL_OFFSET_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in REF_LEVEL_OFFSET_MAP.items()
}

# HDMI Monitor Output
HDMI_OUTPUT_MAP: Final[dict[str, str]] = {
    "AUTO": "auto",
    "1": "monitor_1",
    "2": "monitor_2",
}
HDMI_OUTPUT_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in HDMI_OUTPUT_MAP.items()
}

# Eco Mode
ECO_MODE_MAP: Final[dict[str, str]] = {
    "ON": "on",
    "AUTO": "auto",
    "OFF": "off",
}
ECO_MODE_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in ECO_MODE_MAP.items()
}

# Display Dimmer
DIMMER_MAP: Final[dict[str, str]] = {
    "BRI": "bright",
    "DIM": "dim",
    "DAR": "dark",
    "OFF": "off",
}
DIMMER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DIMMER_MAP.items()
}

# Dialogue Enhancer
DIALOGUE_ENHANCER_MAP: Final[dict[str, str]] = {
    "OFF": "off",
    "LOW": "low",
    "MED": "medium",
    "HIGH": "high",
}
DIALOGUE_ENHANCER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in DIALOGUE_ENHANCER_MAP.items()
}

# Compressed Audio Restorer
RESTORER_MAP: Final[dict[str, str]] = {
    "OFF": "off",
    "LOW": "low",
    "MED": "medium",
    "HI": "high",
}
RESTORER_REVERSE: Final[dict[str, str]] = {
    v: k for k, v in RESTORER_MAP.items()
}

# Channel volume prefixes for the 4 independent subwoofers on AVR-X3800H
SUBWOOFER_CHANNELS: Final[dict[int, str]] = {
    1: "SW",
    2: "SW2",
    3: "SW3",
    4: "SW4",
}

# Telnet initial status queries issued after connecting
TELNET_INIT_QUERIES: Final[tuple[str, ...]] = (
    "PW?",
    "ZM?",
    "MV?",
    "MU?",
    "SI?",
    "MS?",
    "Z2?",
    "Z2MU?",
    "Z3?",
    "Z3MU?",
    "SPPR ?",
    "PSMULTEQ: ?",
    "PSDIRAC ?",
    "PSDYNEQ ?",
    "PSDYNVOL ?",
    "PSREFLEV ?",
    "PSCINEMA EQ. ?",
    "PSDEH ?",
    "PSDIL ?",
    "PSRSTR ?",
    "PSSWL ?",
    "CV?",
    "VSMONI ?",
    "ECO?",
    "DIM ?",
    "SSINFAISFOR ?",
    "SSINFAISFSV ?",
    "SSINFAISSIG ?",
)
