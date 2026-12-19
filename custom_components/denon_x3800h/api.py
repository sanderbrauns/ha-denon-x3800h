"""Async Web Control (port 11080) + Telnet (port 23) + AppCommand (port 8080) client."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
import logging
import re
from typing import Any
from urllib.parse import quote
import xml.etree.ElementTree as ET

from .const import (
    APP_SOURCE_TO_TELNET,
    AUDYSSEY_MULTEQ_MAP,
    AUDYSSEY_MULTEQ_REVERSE,
    DEFAULT_HTTP_PORT,
    DEFAULT_MAX_VOLUME,
    DEFAULT_TELNET_PORT,
    DEFAULT_TIMEOUT,
    DEFAULT_WEB_PORT,
    DIALOGUE_ENHANCER_MAP,
    DIALOGUE_ENHANCER_REVERSE,
    DIMMER_MAP,
    DIMMER_REVERSE,
    DIRAC_FILTER_MAP,
    DIRAC_FILTER_REVERSE,
    DYNAMIC_VOLUME_MAP,
    DYNAMIC_VOLUME_REVERSE,
    ECO_MODE_MAP,
    ECO_MODE_REVERSE,
    HDMI_OUTPUT_MAP,
    HDMI_OUTPUT_REVERSE,
    LEGACY_APP_COMMAND_PORT,
    REF_LEVEL_OFFSET_MAP,
    REF_LEVEL_OFFSET_REVERSE,
    RESTORER_MAP,
    RESTORER_REVERSE,
    SOUND_MODES,
    SPEAKER_PRESET_MAP,
    SPEAKER_PRESET_REVERSE,
    SUBWOOFER_CHANNELS,
    TELNET_COMMAND_SPACING,
    TELNET_INIT_QUERIES,
    TELNET_RECONNECT_MAX_DELAY,
    TELNET_RECONNECT_MIN_DELAY,
    URL_APP_COMMAND,
    URL_APP_COMMAND_0300,
    URL_DEVICE_INFO,
    URL_DIRECT_COMMAND,
    WEB_AUDIO_GET,
    WEB_AUDIO_SET,
    WEB_AUTO_STANDBY_MAIN_MAP,
    WEB_AUTO_STANDBY_MAIN_REVERSE,
    WEB_BT_OUTPUT_MAP,
    WEB_BT_OUTPUT_REVERSE,
    WEB_CHANNEL_INDEX_CENTER,
    WEB_CONTROL_GET,
    WEB_CONTROL_SET,
    WEB_DIALOGUE_ENHANCER_MAP,
    WEB_DIALOGUE_ENHANCER_REVERSE,
    WEB_DIMMER_MAP,
    WEB_DIMMER_REVERSE,
    WEB_DIRAC_MAP,
    WEB_DIRAC_REVERSE,
    WEB_DYNAMIC_VOLUME_MAP,
    WEB_DYNAMIC_VOLUME_REVERSE,
    WEB_ECO_MODE_MAP,
    WEB_ECO_MODE_REVERSE,
    WEB_GENERAL_GET,
    WEB_GENERAL_SET,
    WEB_GLOBALS_GET,
    WEB_GLOBALS_SET,
    WEB_HDMI_OUTPUT_MAP,
    WEB_HDMI_OUTPUT_REVERSE,
    WEB_INFO_GET,
    WEB_MULTEQ_MAP,
    WEB_MULTEQ_REVERSE,
    WEB_OPTION_GET,
    WEB_OPTION_SET,
    WEB_REQUEST_SPACING,
    WEB_RESTORER_MAP,
    WEB_RESTORER_REVERSE,
    WEB_SPEAKER_LABELS,
    WEB_SUBWOOFER_CHANNEL_INDICES,
    WEB_VIDEO_GET,
    WEB_VIDEO_MODE_MAP,
    WEB_VIDEO_MODE_REVERSE,
    WEB_VIDEO_SET,
)
from .state import (
    DeviceMetadata,
    ReceiverState,
    decode_denon_trim_db,
    decode_denon_volume,
    encode_denon_trim_db,
    encode_denon_volume,
)

_LOGGER = logging.getLogger(__name__)

_RE_CV_SUB = re.compile(r"^CV(SW[2-4]?)\s+(.+)$")
_RE_PSSWL_NUM = re.compile(r"^PSSWL([2-4]?)\s+(.+)$")
_RE_MV_VAL = re.compile(r"^MV(\d{2,3})$")
_RE_MVMAX = re.compile(r"^MVMAX\s+(\d{2,3})$")
_RE_ZONE_VOL = re.compile(r"^Z([23])(\d{2,3})$")

_WEB_ZONE_TAGS = {1: "MainZone", 2: "Zone2", 3: "Zone3"}
_WEB_CONTROL_ZONE_TYPES = {1: 4, 2: 5, 3: 6}

StateCallback = Callable[[ReceiverState], None]


class DenonX3800HError(Exception):
    """Base exception for Denon AVR-X3800H errors."""


class DenonConnectionError(DenonX3800HError):
    """Raised when the receiver cannot be reached."""


class DenonCommandError(DenonX3800HError):
    """Raised when an invalid or failed command is executed."""


def _clean_signal_value(value: str | None) -> str | None:
    """Normalize empty/placeholder Denon telemetry values to None."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped or stripped.upper() in ("NON", "NONE", "---", "--", "UNKNOWN", "NO SIGNAL"):
        return None
    return stripped


def _normalize_source_code(raw: str) -> str:
    """Normalize an AppCommand or Telnet source identifier to a Telnet source code."""
    cleaned = " ".join(raw.strip().split())
    upper = cleaned.upper()
    if upper in APP_SOURCE_TO_TELNET:
        return APP_SOURCE_TO_TELNET[upper]
    return upper


def _parse_on_off(value: str | None) -> bool | None:
    """Parse ON/OFF/STANDBY strings into bool."""
    if value is None:
        return None
    upper = value.strip().upper()
    if upper == "ON":
        return True
    if upper in ("OFF", "STANDBY"):
        return False
    return None


def _parse_web_bool(value: str | None) -> bool | None:
    """Parse Denon Web Control '1' (On) / '2' (Off) values."""
    if value is None:
        return None
    s = value.strip()
    if s == "1":
        return True
    if s == "2":
        return False
    return None


def _parse_web_power(value: str | None) -> bool | None:
    """Parse Denon Web Control power ('1'=On, '3'=Standby/Off, '2'=Off)."""
    if value is None:
        return None
    s = value.strip()
    if s == "1":
        return True
    if s in ("2", "3"):
        return False
    return None


def _parse_web_tenths(value: str | None) -> float | None:
    """Parse Denon Web Control tenths integer (e.g. '485' -> 48.5, '-25' -> -2.5)."""
    if value is None:
        return None
    s = value.strip()
    if not s or s in ("--", "---"):
        return None
    try:
        return round(int(s) / 10.0, 1)
    except ValueError:
        try:
            return round(float(s), 1)
        except ValueError:
            return None


def _parse_int(value: str | None) -> int | None:
    """Safely parse an integer string."""
    if value is None:
        return None
    try:
        return int(value.strip())
    except ValueError:
        return None


class DenonX3800HClient:
    """Direct Web Control (11080) + Telnet (23) + AppCommand (8080) client for AVR/AVC-X3800H."""

    def __init__(
        self,
        host: str,
        *,
        http_port: int = DEFAULT_HTTP_PORT,
        telnet_port: int = DEFAULT_TELNET_PORT,
        use_telnet: bool = True,
        use_https: bool = False,
        show_all_sources: bool = False,
        timeout: float = DEFAULT_TIMEOUT,
        session: Any | None = None,
        command_spacing: float = TELNET_COMMAND_SPACING,
        web_spacing: float = WEB_REQUEST_SPACING,
    ) -> None:
        """Initialize the Denon X3800H client."""
        self.host = host
        self.http_port = http_port
        self.telnet_port = telnet_port
        self.use_telnet = use_telnet
        self.use_https = use_https
        self.timeout = timeout
        self._session = session
        self._owns_session = False
        self._command_spacing = command_spacing
        self._web_spacing = web_spacing

        # Default to Web Control on port 11080; legacy AppCommand if explicitly configured on 8080
        # (with automatic switch to 11080 if 8080 returns empty <rx/>)
        self._use_web_control = http_port != LEGACY_APP_COMMAND_PORT
        self._active_http_port = http_port

        self.state = ReceiverState(
            telnet_enabled=use_telnet,
            show_all_sources=show_all_sources,
            http_api_mode="web_control" if self._use_web_control else "app_command",
        )
        self._callbacks: list[StateCallback] = []

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._telnet_task: asyncio.Task[None] | None = None
        self._closing = False
        self._send_lock = asyncio.Lock()
        self._web_lock = asyncio.Lock()
        self._last_command_ts: float = 0.0
        self._last_web_ts: float = 0.0

    @property
    def base_url(self) -> str:
        """Return active base HTTP(S) URL for the receiver."""
        scheme = "https" if self.use_https else "http"
        return f"{scheme}://{self.host}:{self._active_http_port}"

    @property
    def web_control_active(self) -> bool:
        """Return True when communicating via Denon Web Control (/ajax/*)."""
        return self._use_web_control

    @property
    def telnet_connected(self) -> bool:
        """Return True if the persistent Telnet stream is connected."""
        return self.state.telnet_connected

    def register_callback(self, callback: StateCallback) -> Callable[[], None]:
        """Register a listener invoked whenever receiver state changes."""
        self._callbacks.append(callback)

        def _remove() -> None:
            if callback in self._callbacks:
                self._callbacks.remove(callback)

        return _remove

    def _notify_callbacks(self) -> None:
        """Notify all registered listeners of a state change."""
        for cb in list(self._callbacks):
            try:
                cb(self.state)
            except Exception:  # pragma: no cover - defensive callback isolation
                _LOGGER.exception("Error in Denon AVR-X3800H state callback")

    async def _get_session(self) -> Any:
        """Return the active aiohttp ClientSession, creating one lazily if needed."""
        if self._session is None:
            import aiohttp

            self._session = aiohttp.ClientSession()
            self._owns_session = True
        return self._session

    async def async_start(self) -> None:
        """Start the persistent Telnet listener (if enabled)."""
        self._closing = False
        self.state.telnet_enabled = self.use_telnet
        if self.use_telnet and (self._telnet_task is None or self._telnet_task.done()):
            self._telnet_task = asyncio.create_task(
                self._telnet_loop(),
                name=f"denon_x3800h_telnet_{self.host}",
            )

    async def async_close(self) -> None:
        """Stop the Telnet listener and release resources."""
        self._closing = True
        if self._telnet_task is not None:
            self._telnet_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._telnet_task
            self._telnet_task = None
        await self._close_telnet_stream()
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None
            self._owns_session = False

    async def _close_telnet_stream(self) -> None:
        """Close the underlying TCP stream."""
        writer = self._writer
        self._reader = None
        self._writer = None
        was_connected = self.state.telnet_connected
        self.state.telnet_connected = False
        if writer is not None:
            with contextlib.suppress(Exception):
                writer.close()
                await writer.wait_closed()
        if was_connected:
            self._notify_callbacks()

    async def _telnet_loop(self) -> None:
        """Maintain a persistent Telnet connection with exponential backoff."""
        delay = TELNET_RECONNECT_MIN_DELAY
        while not self._closing:
            try:
                _LOGGER.debug("Connecting Telnet to %s:%s", self.host, self.telnet_port)
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.host, self.telnet_port),
                    timeout=self.timeout,
                )
                self._reader = reader
                self._writer = writer
                self.state.telnet_connected = True
                delay = TELNET_RECONNECT_MIN_DELAY
                _LOGGER.info(
                    "Connected Telnet to Denon AVR-X3800H at %s:%s",
                    self.host,
                    self.telnet_port,
                )
                self._notify_callbacks()

                init_task = asyncio.create_task(self._send_initial_telnet_queries())
                try:
                    await self._read_telnet_stream(reader)
                finally:
                    init_task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await init_task
            except asyncio.CancelledError:
                break
            except (OSError, TimeoutError) as err:
                _LOGGER.debug(
                    "Telnet connection to %s:%s failed/lost: %s",
                    self.host,
                    self.telnet_port,
                    err,
                )
            except Exception:
                _LOGGER.exception("Unexpected error in Denon Telnet loop")
            finally:
                await self._close_telnet_stream()

            if self._closing:
                break
            await asyncio.sleep(delay)
            delay = min(delay * 2.0, TELNET_RECONNECT_MAX_DELAY)

    async def _send_initial_telnet_queries(self) -> None:
        """Issue initial Telnet status queries so state populates immediately."""
        for query in TELNET_INIT_QUERIES:
            if self._closing or not self.state.telnet_connected:
                return
            try:
                await self._write_telnet_line(query)
            except DenonX3800HError:
                return

    async def _read_telnet_stream(self, reader: asyncio.StreamReader) -> None:
        """Read CR-delimited Denon Telnet frames until EOF."""
        buffer = bytearray()
        while not self._closing:
            chunk = await reader.read(4096)
            if not chunk:
                return
            buffer.extend(chunk)
            while b"\r" in buffer:
                raw_line, _, rest = buffer.partition(b"\r")
                buffer = bytearray(rest)
                line = raw_line.decode("utf-8", errors="ignore").strip("\n\r ")
                if not line:
                    continue
                if self.process_telnet_line(line):
                    self._notify_callbacks()

    async def _write_telnet_line(self, command: str) -> None:
        """Send a single ASCII command over the active Telnet socket with pacing."""
        async with self._send_lock:
            writer = self._writer
            if writer is None or writer.is_closing():
                raise DenonConnectionError("Telnet connection is not active")
            loop = asyncio.get_running_loop()
            now = loop.time()
            wait_for = self._command_spacing - (now - self._last_command_ts)
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            try:
                writer.write(f"{command}\r".encode("ascii"))
                await asyncio.wait_for(writer.drain(), timeout=self.timeout)
                self._last_command_ts = loop.time()
            except (OSError, TimeoutError) as err:
                raise DenonConnectionError(
                    f"Failed sending Telnet command '{command}': {err}"
                ) from err

    async def async_send_command(self, command: str) -> None:
        """Send a raw Denon command via Telnet (with automatic HTTP direct fallback)."""
        cleaned = command.strip()
        if not cleaned:
            raise DenonCommandError("Command cannot be empty")
        if self.use_telnet and self.state.telnet_connected and self._writer is not None:
            try:
                await self._write_telnet_line(cleaned)
                return
            except DenonConnectionError as err:
                _LOGGER.debug("Telnet send failed (%s); falling back to HTTP direct command", err)
        await self._http_send_direct_command(cleaned)

    # ------------------------------------------------------------------
    # Telnet event parser
    # ------------------------------------------------------------------

    def process_telnet_line(self, line: str) -> bool:
        """Parse a single Denon Telnet event line and mutate `self.state`."""
        msg = line.strip()
        if not msg:
            return False

        self.state.last_telnet_event = msg

        if msg == "PWON":
            self.state.system_power = True
            return True
        if msg == "PWSTANDBY":
            self.state.system_power = False
            self.state.zones[1].power = False
            return True
        if msg == "ZMON":
            self.state.zones[1].power = True
            self.state.system_power = True
            return True
        if msg == "ZMOFF":
            self.state.zones[1].power = False
            return True

        if m := _RE_MVMAX.match(msg):
            val = decode_denon_volume(m.group(1))
            if val is not None:
                self.state.zones[1].max_volume_raw = val
                return True
            return False
        if m := _RE_MV_VAL.match(msg):
            val = decode_denon_volume(m.group(1))
            if val is not None:
                self.state.zones[1].volume_raw = val
                return True
            return False

        if msg == "MUON":
            self.state.zones[1].muted = True
            return True
        if msg == "MUOFF":
            self.state.zones[1].muted = False
            return True

        if msg.startswith("SI"):
            source = msg[2:].strip()
            if source and source != "?":
                code = _normalize_source_code(source)
                self.state.zones[1].source_code = code
                if code not in self.state.sources:
                    self.state.sources[code] = source
                return True
            return False

        if msg.startswith("MS") and not msg.startswith("MSQUICK"):
            mode = msg[2:].strip()
            if mode and mode != "?":
                self.state.zones[1].sound_mode = SOUND_MODES.get(mode, mode)
                return True
            return False

        if msg.startswith(("Z2", "Z3")):
            return self._parse_secondary_zone(msg)

        if msg.startswith("SPPR "):
            val = msg[5:].strip()
            if val in SPEAKER_PRESET_MAP:
                self.state.audio_eq.speaker_preset = SPEAKER_PRESET_MAP[val]
                return True
            return False

        if msg.startswith("PSMULTEQ:"):
            val = msg[len("PSMULTEQ:") :].strip()
            if val in AUDYSSEY_MULTEQ_MAP:
                self.state.audio_eq.audyssey_multeq = AUDYSSEY_MULTEQ_MAP[val]
                return True
            return False

        if msg.startswith("PSDIRAC "):
            val = msg[len("PSDIRAC ") :].strip().upper()
            if val in DIRAC_FILTER_MAP:
                self.state.audio_eq.dirac_filter = DIRAC_FILTER_MAP[val]
                return True
            return False

        if msg.startswith("PSDYNEQ "):
            parsed = _parse_on_off(msg[len("PSDYNEQ ") :])
            if parsed is not None:
                self.state.audio_eq.dynamic_eq = parsed
                return True
            return False

        if msg.startswith("PSDYNVOL "):
            val = msg[len("PSDYNVOL ") :].strip().upper()
            if val in DYNAMIC_VOLUME_MAP:
                self.state.audio_eq.dynamic_volume = DYNAMIC_VOLUME_MAP[val]
                return True
            return False

        if msg.startswith("PSREFLEV "):
            val = msg[len("PSREFLEV ") :].strip()
            if val in REF_LEVEL_OFFSET_MAP:
                self.state.audio_eq.ref_level_offset = REF_LEVEL_OFFSET_MAP[val]
                return True
            return False

        if msg.startswith("PSCINEMA EQ."):
            parsed = _parse_on_off(msg[len("PSCINEMA EQ.") :])
            if parsed is not None:
                self.state.audio_eq.cinema_eq = parsed
                return True
            return False

        if msg.startswith("PSDEH "):
            val = msg[len("PSDEH ") :].strip().upper()
            if val in DIALOGUE_ENHANCER_MAP:
                self.state.audio_eq.dialogue_enhancer = DIALOGUE_ENHANCER_MAP[val]
                return True
            return False

        if msg.startswith("PSDIL "):
            val = msg[len("PSDIL ") :].strip().upper()
            parsed = _parse_on_off(val)
            if parsed is not None:
                self.state.audio_eq.dialog_level_adjust = parsed
                return True
            db_val = decode_denon_trim_db(val)
            if db_val is not None:
                self.state.audio_eq.dialog_level_db = db_val
                return True
            return False

        if msg.startswith("PSRSTR "):
            val = msg[len("PSRSTR ") :].strip().upper()
            if val in RESTORER_MAP:
                self.state.audio_eq.audio_restorer = RESTORER_MAP[val]
                return True
            return False

        if m := _RE_PSSWL_NUM.match(msg):
            sub_str, val_str = m.group(1), m.group(2).strip().upper()
            if sub_str == "" and val_str in ("ON", "OFF"):
                self.state.audio_eq.subwoofer_level_adjust = val_str == "ON"
                return True
            db_val = decode_denon_trim_db(val_str)
            if db_val is not None:
                sub_idx = int(sub_str) if sub_str else 1
                self.state.audio_eq.subwoofer_levels_db[sub_idx] = db_val
                return True
            return False

        if m := _RE_CV_SUB.match(msg):
            chan, val_str = m.group(1), m.group(2).strip()
            sub_idx = 1 if chan == "SW" else int(chan[-1])
            db_val = decode_denon_trim_db(val_str)
            if db_val is not None:
                self.state.audio_eq.subwoofer_levels_db[sub_idx] = db_val
                return True
            return False

        if msg.startswith("VSMONI"):
            val = msg[len("VSMONI") :].strip().upper()
            if val in HDMI_OUTPUT_MAP:
                self.state.video_device.hdmi_output = HDMI_OUTPUT_MAP[val]
                return True
            return False

        if msg.startswith("ECO"):
            val = msg[len("ECO") :].strip().upper()
            if val in ECO_MODE_MAP:
                self.state.video_device.eco_mode = ECO_MODE_MAP[val]
                return True
            return False

        if msg.startswith("DIM "):
            val = msg[len("DIM ") :].strip().upper()
            if val in DIMMER_MAP:
                self.state.video_device.dimmer = DIMMER_MAP[val]
                return True
            return False

        if msg.startswith("SSINFAISFOR "):
            self.state.signal_info.audio_format = _clean_signal_value(msg[len("SSINFAISFOR ") :])
            return True
        if msg.startswith("SSINFAISFSV "):
            self.state.signal_info.audio_sample_rate = _clean_signal_value(
                msg[len("SSINFAISFSV ") :]
            )
            return True
        if msg.startswith("SSINFAISSIG "):
            self.state.signal_info.audio_input_signal = _clean_signal_value(
                msg[len("SSINFAISSIG ") :]
            )
            return True

        return False

    def _parse_secondary_zone(self, msg: str) -> bool:
        """Parse Z2* and Z3* Telnet event lines."""
        zone_num = int(msg[1])
        zone = self.state.zones[zone_num]
        payload = msg[2:]

        if payload == "ON":
            zone.power = True
            return True
        if payload == "OFF":
            zone.power = False
            return True
        if payload == "MUON":
            zone.muted = True
            return True
        if payload == "MUOFF":
            zone.muted = False
            return True
        if m := _RE_ZONE_VOL.match(msg):
            val = decode_denon_volume(m.group(2))
            if val is not None:
                zone.volume_raw = val
                return True
            return False

        ignored_prefixes = ("QUICK", "CS", "CV", "HPF", "PS", "FA", "SL", "STBY", "?")
        if not payload or payload.startswith(ignored_prefixes):
            return False

        code = _normalize_source_code(payload)
        zone.source_code = code
        if code != "SOURCE" and code not in self.state.sources:
            self.state.sources[code] = payload.strip()
        return True

    # ------------------------------------------------------------------
    # Low-level HTTP helpers (Web Control + Legacy AppCommand)
    # ------------------------------------------------------------------

    async def _http_post_xml(self, path: str, xml_body: str, *, port: int | None = None) -> ET.Element:
        """POST an XML payload to the AVR and return the parsed ElementTree root."""
        session = await self._get_session()
        scheme = "https" if self.use_https else "http"
        target_port = port or self._active_http_port
        url = f"{scheme}://{self.host}:{target_port}{path}"
        headers = {"Content-Type": "text/xml; charset=utf-8"}
        try:
            async with session.post(
                url,
                data=xml_body.encode("utf-8"),
                headers=headers,
                timeout=self.timeout,
            ) as resp:
                if resp.status >= 400:
                    raise DenonConnectionError(f"HTTP {resp.status} from {url}")
                text = await resp.text()
        except DenonX3800HError:
            raise
        except Exception as err:
            raise DenonConnectionError(f"HTTP POST to {url} failed: {err}") from err

        try:
            return ET.fromstring(text)
        except ET.ParseError as err:
            raise DenonCommandError(f"Invalid XML from {url}: {err}") from err

    async def _http_get_text(self, path: str, *, port: int | None = None) -> str:
        """GET a URL on the AVR and return response text."""
        session = await self._get_session()
        scheme = "https" if self.use_https else "http"
        target_port = port or self._active_http_port
        url = f"{scheme}://{self.host}:{target_port}{path}"
        try:
            async with session.get(url, timeout=self.timeout) as resp:
                if resp.status >= 400:
                    raise DenonConnectionError(f"HTTP {resp.status} from {url}")
                return await resp.text()
        except DenonX3800HError:
            raise
        except Exception as err:
            raise DenonConnectionError(f"HTTP GET to {url} failed: {err}") from err

    async def _web_get_xml(self, endpoint: str, config_type: int) -> ET.Element:
        """Serialized, paced GET to Denon Web Control `/ajax/*/get_config?type=N`."""
        async with self._web_lock:
            loop = asyncio.get_running_loop()
            wait_for = self._web_spacing - (loop.time() - self._last_web_ts)
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            text = await self._http_get_text(f"{endpoint}?type={config_type}")
            self._last_web_ts = loop.time()
        try:
            return ET.fromstring(text)
        except ET.ParseError as err:
            raise DenonCommandError(
                f"Invalid Web Control XML from {endpoint}?type={config_type}: {err}"
            ) from err

    async def _web_set_xml(self, endpoint: str, config_type: int, data_xml: str) -> None:
        """Serialized, paced GET to Denon Web Control `/ajax/*/set_config?type=N&data=...`."""
        encoded = quote(data_xml, safe="")
        async with self._web_lock:
            loop = asyncio.get_running_loop()
            wait_for = self._web_spacing - (loop.time() - self._last_web_ts)
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            await self._http_get_text(f"{endpoint}?type={config_type}&data={encoded}")
            self._last_web_ts = loop.time()

    async def _http_send_direct_command(self, command: str) -> None:
        """Send a Denon control command over legacy HTTP GET fallback (port 8080)."""
        encoded = quote(command, safe="")
        port = LEGACY_APP_COMMAND_PORT if self._use_web_control else self._active_http_port
        await self._http_get_text(f"{URL_DIRECT_COMMAND}?{encoded}", port=port)

    # ------------------------------------------------------------------
    # Device discovery & full state polling (Web Control + Legacy fallback)
    # ------------------------------------------------------------------

    async def async_fetch_device_info(self) -> DeviceMetadata:
        """Query AVR identity (friendly name, model, MAC, firmware) for setup & DeviceInfo."""
        if self._use_web_control:
            await self._fetch_device_info_web_control()
        else:
            # Try legacy port 8080 first; if empty, probe port 11080 Web Control
            got_legacy = False
            try:
                root = await self._http_post_xml(
                    URL_APP_COMMAND,
                    '<?xml version="1.0" encoding="utf-8"?>'
                    '<tx><cmd id="1">GetFriendlyName</cmd></tx>',
                )
                friendly = root.findtext(".//friendlyname")
                if friendly and friendly.strip():
                    self.state.device.friendly_name = friendly.strip()
                    got_legacy = True
            except DenonX3800HError as err:
                _LOGGER.debug("Legacy GetFriendlyName failed: %s", err)

            if not got_legacy:
                await self._try_switch_to_web_control()

        # Also attempt Deviceinfo.xml on port 8080 for MAC address / model if available
        try:
            xml_text = await self._http_get_text(URL_DEVICE_INFO, port=LEGACY_APP_COMMAND_PORT)
            info_root = ET.fromstring(xml_text)
            model = info_root.findtext(".//ModelName") or info_root.findtext(".//BrandCode")
            if model and model.strip():
                self.state.device.model_name = model.strip()
            mac = info_root.findtext(".//MacAddress")
            if mac and mac.strip():
                self.state.device.mac_address = mac.strip().upper()
            fw = info_root.findtext(".//DeviceInfo/FirmwareVersion") or info_root.findtext(
                ".//FirmwareVersion"
            )
            if fw and fw.strip():
                self.state.device.firmware_version = fw.strip()
        except (DenonX3800HError, ET.ParseError) as err:
            _LOGGER.debug("Deviceinfo.xml unavailable: %s", err)

        return self.state.device

    async def _fetch_device_info_web_control(self) -> None:
        """Fetch FriendlyName and Firmware version via Web Control (port 11080)."""
        root = await self._web_get_xml(WEB_GLOBALS_GET, 3)
        friendly = root.text if root.tag == "FriendlyName" else root.findtext(".//FriendlyName")
        if friendly and friendly.strip():
            name = friendly.strip()
            self.state.device.friendly_name = name
            # Infer exact model (e.g. 'Denon AVC-X3800H' -> 'AVC-X3800H')
            for prefix in ("Denon ", "Marantz "):
                if name.startswith(prefix) and len(name) > len(prefix):
                    self.state.device.model_name = name[len(prefix) :].strip()
                    break

        with contextlib.suppress(DenonX3800HError):
            gen_info = await self._web_get_xml(WEB_GENERAL_GET, 12)
            self._parse_web_general_info(gen_info)

    async def _try_switch_to_web_control(self) -> bool:
        """Probe port 11080 Web Control and switch mode if available."""
        prev_port = self._active_http_port
        prev_mode = self._use_web_control
        self._active_http_port = DEFAULT_WEB_PORT
        self._use_web_control = True
        try:
            await self._fetch_device_info_web_control()
            self.state.http_api_mode = "web_control"
            _LOGGER.info(
                "Port %s AppCommand.xml returned empty; switched to Denon Web Control on port %s",
                prev_port,
                DEFAULT_WEB_PORT,
            )
            return True
        except DenonX3800HError:
            self._active_http_port = prev_port
            self._use_web_control = prev_mode
            return False

    async def async_poll_http(self) -> ReceiverState:
        """Poll the AVR using Web Control (port 11080) or legacy AppCommand (port 8080)."""
        if self._use_web_control:
            return await self._poll_web_control()

        # Legacy port 8080 path with automatic upgrade to 11080 when <rx/> is empty
        sent_commands = [
            "GetAllZonePowerStatus",
            "GetAllZoneSource",
            "GetAllZoneVolume",
            "GetAllZoneMuteStatus",
            "GetSurroundModeStatus",
            "GetRenameSource",
            "GetDeletedSource",
            "GetECOStatus",
            "GetDIMStatus",
            "GetFriendlyName",
        ]
        cmd_xml = "".join(f'<cmd id="1">{name}</cmd>' for name in sent_commands)
        app_cmd_payload = f'<?xml version="1.0" encoding="utf-8"?><tx>{cmd_xml}</tx>'
        root = await self._http_post_xml(URL_APP_COMMAND, app_cmd_payload)
        if not root.findall("./cmd"):
            if await self._try_switch_to_web_control():
                return await self._poll_web_control()
        else:
            self._parse_app_command_response(root, sent_commands=sent_commands)

        app_0300_payload = (
            '<?xml version="1.0" encoding="utf-8"?>'
            "<tx>"
            '<cmd id="3">'
            "<name>GetAudioInfo</name>"
            "<list>"
            '<param name="inputmode"></param>'
            '<param name="format"></param>'
            '<param name="fs"></param>'
            '<param name="sigchannel"></param>'
            "</list>"
            "</cmd>"
            '<cmd id="3">'
            "<name>GetVideoInfo</name>"
            "<list>"
            '<param name="inputres"></param>'
            '<param name="outputres"></param>'
            '<param name="colorspace"></param>'
            '<param name="hdr"></param>'
            "</list>"
            "</cmd>"
            "</tx>"
        )
        try:
            root_0300 = await self._http_post_xml(URL_APP_COMMAND_0300, app_0300_payload)
            self._parse_app_command_0300_response(root_0300)
        except DenonX3800HError as err:
            _LOGGER.debug("AppCommand0300 poll skipped/failed: %s", err)

        return self.state

    # ------------------------------------------------------------------
    # Denon Web Control (port 11080) poll & XML parsers
    # ------------------------------------------------------------------

    async def _poll_web_control(self) -> ReceiverState:
        """Poll all supported Web Control endpoints on port 11080 cleanly and sequentially."""
        self.state.http_api_mode = "web_control"

        # 1. Core global state (must succeed to confirm receiver reachability)
        power_root = await self._web_get_xml(WEB_GLOBALS_GET, 4)
        present_zones = self._parse_web_globals_power(power_root)

        vol_root = await self._web_get_xml(WEB_GLOBALS_GET, 12)
        self._parse_web_globals_volume(vol_root)

        sources_root = await self._web_get_xml(WEB_GLOBALS_GET, 7)
        self._parse_web_globals_sources(sources_root)

        # Optional globals (non-fatal)
        for g_type, parser in (
            (3, self._parse_web_friendly_name),
            (6, self._parse_web_zone_rename),
            (8, self._parse_web_setup_lock),
            (10, self._parse_web_speaker_preset),
        ):
            with contextlib.suppress(DenonX3800HError):
                parser(await self._web_get_xml(WEB_GLOBALS_GET, g_type))

        # 2. Zone control & live sound modes
        for z_num in sorted(present_zones):
            c_type = _WEB_CONTROL_ZONE_TYPES.get(z_num)
            if c_type is not None:
                with contextlib.suppress(DenonX3800HError):
                    self._parse_web_control_zone(
                        z_num, await self._web_get_xml(WEB_CONTROL_GET, c_type)
                    )

        with contextlib.suppress(DenonX3800HError):
            self._parse_web_footer(await self._web_get_xml(WEB_CONTROL_GET, 8))

        with contextlib.suppress(DenonX3800HError):
            self._parse_web_sound_modes(await self._web_get_xml(WEB_CONTROL_GET, 9))

        # 3. Live Audio & Video Info diagnostics
        for i_type, parser in (
            (1, self._parse_web_info_general),
            (2, self._parse_web_info_audio),
            (3, self._parse_web_info_video),
        ):
            with contextlib.suppress(DenonX3800HError):
                parser(await self._web_get_xml(WEB_INFO_GET, i_type))

        # 4. Option Menu (discover enabled options via option?type=1 first!)
        enabled_options: set[int] = set()
        with contextlib.suppress(DenonX3800HError):
            opt_menu = await self._web_get_xml(WEB_OPTION_GET, 1)
            enabled_options = self._parse_web_option_menu(opt_menu)

        option_parsers: dict[int, Callable[[ET.Element], None]] = {
            2: self._parse_web_option_dialog_enhancer,
            3: self._parse_web_option_channel_level,
            4: self._parse_web_option_tone,
            5: self._parse_web_option_balance,
            6: self._parse_web_option_subwoofer,
            7: self._parse_web_option_dirac,
            8: self._parse_web_option_audio_delay,
            9: self._parse_web_option_tactile,
            11: self._parse_web_option_all_zone_stereo,
            12: self._parse_web_option_bt_transmitter,
            14: self._parse_web_option_channel_monitoring,
        }
        for opt_type, parser in option_parsers.items():
            if enabled_options and opt_type not in enabled_options:
                continue
            with contextlib.suppress(DenonX3800HError):
                parser(await self._web_get_xml(WEB_OPTION_GET, opt_type))

        # 5. Audio settings (Surround Params, Restorer, Audyssey)
        for a_type, parser in (
            (4, self._parse_web_audio_surround),
            (5, self._parse_web_audio_restorer),
            (9, self._parse_web_audio_audyssey),
        ):
            with contextlib.suppress(DenonX3800HError):
                parser(await self._web_get_xml(WEB_AUDIO_GET, a_type))

        # 6. Video settings (HDMI Setup, Output Settings)
        for v_type, parser in (
            (3, self._parse_web_video_hdmi_setup),
            (4, self._parse_web_video_output),
        ):
            with contextlib.suppress(DenonX3800HError):
                parser(await self._web_get_xml(WEB_VIDEO_GET, v_type))

        # 7. General settings (ECO, Front Display Dimmer, Information, Auto Standby)
        for gen_type, parser in (
            (3, self._parse_web_general_eco),
            (10, self._parse_web_general_dimmer),
            (12, self._parse_web_general_info),
            (17, self._parse_web_general_auto_standby),
        ):
            with contextlib.suppress(DenonX3800HError):
                parser(await self._web_get_xml(WEB_GENERAL_GET, gen_type))

        return self.state

    def _parse_web_friendly_name(self, root: ET.Element) -> None:
        name = root.text if root.tag == "FriendlyName" else root.findtext(".//FriendlyName")
        if name and name.strip():
            self.state.device.friendly_name = name.strip()

    def _parse_web_globals_power(self, root: ET.Element) -> set[int]:
        present: set[int] = set()
        for zone_num, tag in _WEB_ZONE_TAGS.items():
            z_el = root.find(tag)
            if z_el is None:
                continue
            present.add(zone_num)
            pwr = _parse_web_power(z_el.findtext("Power"))
            if pwr is not None:
                self.state.zones[zone_num].power = pwr
                if zone_num == 1:
                    self.state.system_power = pwr
        return present or {1}

    def _parse_web_globals_volume(self, root: ET.Element) -> None:
        for zone_num, tag in _WEB_ZONE_TAGS.items():
            z_el = root.find(tag)
            if z_el is None:
                continue
            zone = self.state.zones[zone_num]
            vol = _parse_web_tenths(z_el.findtext("Volume"))
            if vol is not None:
                zone.volume_raw = vol
            max_vol = _parse_int(z_el.findtext("Max")) or _parse_int(z_el.findtext("VolumeLimit"))
            if max_vol is not None and 1 <= max_vol <= 98:
                zone.max_volume_raw = float(max_vol)
            mute = _parse_web_bool(z_el.findtext("Mute"))
            if mute is not None:
                zone.muted = mute

    def _parse_web_zone_rename(self, root: ET.Element) -> None:
        for zone_num, tag in _WEB_ZONE_TAGS.items():
            name = root.findtext(tag)
            if name and name.strip():
                self.state.zones[zone_num].name = name.strip()

    def _parse_web_globals_sources(self, root: ET.Element) -> None:
        """Parse `<SourceList><Zone zone="1" index="1"><Source index="1"><Name>...</Name></Source>...`."""
        for z_el in root.findall(".//Zone"):
            z_num = _parse_int(z_el.attrib.get("zone"))
            if z_num not in self.state.zones:
                continue
            zone = self.state.zones[z_num]
            selected_idx = z_el.attrib.get("index", "").strip()
            sources: dict[str, str] = {}
            for src_el in z_el.findall("Source"):
                idx = src_el.attrib.get("index", "").strip()
                name = (src_el.findtext("Name") or "").strip()
                if idx and name:
                    sources[idx] = name
            if sources:
                zone.web_sources = sources
            if selected_idx:
                zone.source_index = selected_idx

    def _parse_web_setup_lock(self, root: ET.Element) -> None:
        val = root.text if root.tag == "SetupLock" else root.findtext(".//SetupLock")
        parsed = _parse_web_bool(val)
        if parsed is not None:
            self.state.video_device.setup_lock = parsed

    def _parse_web_speaker_preset(self, root: ET.Element) -> None:
        val = root.text if root.tag == "SpeakerPreset" else root.findtext(".//SpeakerPreset")
        if val and val.strip() in SPEAKER_PRESET_MAP:
            self.state.audio_eq.speaker_preset = SPEAKER_PRESET_MAP[val.strip()]

    def _parse_web_control_zone(self, zone_num: int, root: ET.Element) -> None:
        zone = self.state.zones[zone_num]
        sleep_val = _parse_int(root.findtext("SleepTimer"))
        if sleep_val is not None:
            zone.sleep_timer_min = sleep_val
        if zone_num == 1:
            hdmi_out = (root.findtext("HDMIVideoOutput") or "").strip()
            if hdmi_out in WEB_HDMI_OUTPUT_MAP:
                self.state.video_device.hdmi_output = WEB_HDMI_OUTPUT_MAP[hdmi_out]

    def _parse_web_footer(self, root: ET.Element) -> None:
        mode = _clean_signal_value(root.findtext("SoundMode"))
        if mode:
            self.state.zones[1].sound_mode = mode

    def _parse_web_sound_modes(self, root: ET.Element) -> None:
        modes: dict[str, str] = {}
        selected_label: str | None = None
        for item in root.findall(".//SoundMode/List/Item"):
            idx = item.attrib.get("index", "").strip()
            label = (item.text or "").strip()
            if idx and label:
                modes[idx] = label
                if item.attrib.get("selected", "").strip() == "1":
                    selected_label = label
        if modes:
            self.state.zones[1].web_sound_modes = modes
        if selected_label:
            self.state.zones[1].sound_mode = selected_label

    def _parse_web_info_general(self, root: ET.Element) -> None:
        sig = _clean_signal_value(root.findtext("Signal"))
        if sig:
            self.state.signal_info.audio_format = sig
        sound = _clean_signal_value(root.findtext("Sound"))
        if sound:
            self.state.zones[1].sound_mode = sound

    def _parse_web_info_audio(self, root: ET.Element) -> None:
        in_sig = root.find("InputSignal")
        if in_sig is not None:
            if in_sig.attrib.get("mode") == "channel_icon":
                chans = [
                    WEB_SPEAKER_LABELS.get(sp.attrib.get("index", ""), sp.attrib.get("index", ""))
                    for sp in in_sig.findall(".//Speaker")
                    if (sp.text or "").strip() == "2"
                ]
                self.state.signal_info.audio_input_signal = ", ".join(chans) if chans else None
            elif in_sig.text:
                self.state.signal_info.audio_input_signal = _clean_signal_value(in_sig.text)

        act_sp = root.find("ActiveSpeaker")
        if act_sp is not None:
            sp_list = [
                WEB_SPEAKER_LABELS.get(sp.attrib.get("index", ""), sp.attrib.get("index", ""))
                for sp in act_sp.findall(".//Speaker")
                if (sp.text or "").strip() == "2"
            ]
            self.state.signal_info.audio_active_speakers = ", ".join(sp_list) if sp_list else None

        aud = root.find("Audyssey")
        if aud is not None:
            meq = (aud.findtext("MultEQ") or "").strip()
            if meq in WEB_MULTEQ_MAP:
                self.state.audio_eq.audyssey_multeq = WEB_MULTEQ_MAP[meq]
            deq = _parse_web_bool(aud.findtext("DynamicEQ"))
            if deq is not None:
                self.state.audio_eq.dynamic_eq = deq
            dvol = (aud.findtext("DynamicVolume") or "").strip()
            if dvol in WEB_DYNAMIC_VOLUME_MAP:
                self.state.audio_eq.dynamic_volume = WEB_DYNAMIC_VOLUME_MAP[dvol]

        dirac = root.find("DiracLive")
        if dirac is not None:
            self.state.audio_eq.dirac_active_name = _clean_signal_value(dirac.findtext("Name"))

    def _parse_web_info_video(self, root: ET.Element) -> None:
        si = self.state.signal_info
        si.video_input_resolution = _clean_signal_value(root.findtext("./Resolution/Input"))
        si.video_output_resolution = _clean_signal_value(root.findtext("./Resolution/Output"))
        si.video_hdr = _clean_signal_value(root.findtext("./HDR/Input"))
        si.video_output_hdr = _clean_signal_value(root.findtext("./HDR/Output"))

        cs_in = _clean_signal_value(root.findtext("./ColorSpace/Input"))
        cm_in = _clean_signal_value(root.findtext("./Colorimetry/Input"))
        if cs_in and cm_in:
            si.video_color_space = f"{cs_in} / {cm_in}"
        else:
            si.video_color_space = cs_in or cm_in

        si.video_pixel_depth = _clean_signal_value(root.findtext("./PixelDepth/Input"))
        si.video_frl_rate = _clean_signal_value(root.findtext("./FRLRate/Input"))
        si.video_allm = _parse_web_bool(root.findtext("ALLM"))
        si.video_qms = _parse_web_bool(root.findtext("QMS"))
        si.video_qft = _parse_web_bool(root.findtext("QFT"))

    def _parse_web_option_menu(self, root: ET.Element) -> set[int]:
        """Parse `<ListOptionMenu>` so only receiver-supported option types are queried."""
        tag_to_type = {
            "DialogEnhancer": 2,
            "ChannelLevelAdjust": 3,
            "Tone": 4,
            "Balance": 5,
            "Subwoofer": 6,
            "DiracLive": 7,
            "AudioDelay": 8,
            "TactileTransducer": 9,
            "VideoSelect": 10,
            "AllZoneSelect": 11,
            "BluetoothTransmitter": 12,
            "ChannelLevelMonitoring": 14,
        }
        enabled: set[int] = set()
        for tag, opt_type in tag_to_type.items():
            val = (root.findtext(tag) or "").strip()
            if val in ("1", "3"):
                enabled.add(opt_type)
        return enabled

    def _parse_web_option_dialog_enhancer(self, root: ET.Element) -> None:
        val = root.text if root.tag == "DialogEnhancer" else root.findtext(".//DialogEnhancer")
        if val and val.strip() in WEB_DIALOGUE_ENHANCER_MAP:
            self.state.audio_eq.dialogue_enhancer = WEB_DIALOGUE_ENHANCER_MAP[val.strip()]

    def _parse_web_option_channel_level(self, root: ET.Element) -> None:
        sub_index_to_num = {idx: num for num, idx in WEB_SUBWOOFER_CHANNEL_INDICES.items()}
        for sp in root.findall(".//Speaker"):
            idx = sp.attrib.get("index", "").strip()
            db_val = _parse_web_tenths(sp.text)
            if db_val is None:
                continue
            if idx == WEB_CHANNEL_INDEX_CENTER:
                self.state.audio_eq.center_level_db = db_val
            elif idx in sub_index_to_num:
                self.state.audio_eq.subwoofer_levels_db[sub_index_to_num[idx]] = db_val

    def _parse_web_option_tone(self, root: ET.Element) -> None:
        ctrl = _parse_web_bool(root.findtext("Control"))
        if ctrl is not None:
            self.state.audio_eq.tone_control = ctrl
        bass = _parse_int(root.findtext("Bass"))
        if bass is not None:
            self.state.audio_eq.bass_db = float(bass)
        treble = _parse_int(root.findtext("Treble"))
        if treble is not None:
            self.state.audio_eq.treble_db = float(treble)

    def _parse_web_option_balance(self, root: ET.Element) -> None:
        val = root.text if root.tag == "Balance" else root.findtext(".//Balance")
        bal = _parse_int(val)
        if bal is not None:
            self.state.audio_eq.balance = bal

    def _parse_web_option_subwoofer(self, root: ET.Element) -> None:
        en = _parse_web_bool(root.findtext("Enable"))
        if en is not None:
            self.state.audio_eq.subwoofer_level_adjust = en
        lvl = _parse_web_tenths(root.findtext("Level"))
        if lvl is not None:
            self.state.audio_eq.subwoofer_global_level_db = lvl

    def _parse_web_option_dirac(self, root: ET.Element) -> None:
        val = (root.findtext("Value") or "").strip()
        if val in WEB_DIRAC_MAP:
            self.state.audio_eq.dirac_filter = WEB_DIRAC_MAP[val]
        names: dict[str, str] = {}
        for name_el in root.findall("Name"):
            idx = name_el.attrib.get("index", "").strip()
            label = (name_el.text or "").strip()
            if idx and label:
                slot_num = _parse_int(idx)
                if slot_num is not None:
                    names[f"slot_{slot_num + 1}"] = label
        if names:
            self.state.audio_eq.dirac_slot_names = names

    def _parse_web_option_audio_delay(self, root: ET.Element) -> None:
        lip = _parse_web_bool(root.findtext("AutoLipSync"))
        if lip is not None:
            self.state.audio_eq.auto_lip_sync = lip
        adj = _parse_int(root.findtext("Adjust"))
        if adj is not None:
            self.state.audio_eq.audio_delay_ms = adj
        tv_d = _parse_int(root.findtext("TvDelay"))
        if tv_d is not None:
            self.state.audio_eq.tv_delay_ms = tv_d

    def _parse_web_option_tactile(self, root: ET.Element) -> None:
        en = _parse_web_bool(root.findtext("TactileTransducer"))
        if en is not None:
            self.state.audio_eq.tactile_transducer = en
        lvl = _parse_web_tenths(root.findtext("Level"))
        if lvl is not None:
            self.state.audio_eq.tactile_transducer_level_db = lvl

    def _parse_web_option_all_zone_stereo(self, root: ET.Element) -> None:
        en = _parse_web_bool(root.findtext("Enable"))
        if en is not None:
            self.state.audio_eq.all_zone_stereo = en

    def _parse_web_option_bt_transmitter(self, root: ET.Element) -> None:
        out = (root.findtext("Output") or "").strip()
        if out in WEB_BT_OUTPUT_MAP:
            self.state.audio_eq.bluetooth_transmitter_output = WEB_BT_OUTPUT_MAP[out]
        lvl = _parse_int(root.findtext("Level"))
        if lvl is not None:
            self.state.audio_eq.bluetooth_transmitter_level_db = float(lvl)

    def _parse_web_option_channel_monitoring(self, root: ET.Element) -> None:
        val = (
            root.text
            if root.tag == "ChannelLevelMonitoring"
            else root.findtext(".//ChannelLevelMonitoring")
        )
        en = _parse_web_bool(val)
        if en is not None:
            self.state.audio_eq.channel_level_monitoring = en

    def _parse_web_audio_surround(self, root: ET.Element) -> None:
        ceq = _parse_web_bool(root.findtext("CinemaEQ"))
        if ceq is not None:
            self.state.audio_eq.cinema_eq = ceq
        lm = _parse_web_bool(root.findtext("LoudnessManagement"))
        if lm is not None:
            self.state.audio_eq.loudness_management = lm
        sv = _parse_web_bool(root.findtext("SpeakerVirtualizer"))
        if sv is not None:
            self.state.audio_eq.speaker_virtualizer = sv

    def _parse_web_audio_restorer(self, root: ET.Element) -> None:
        val = root.text if root.tag == "Restorer" else root.findtext(".//Restorer")
        if val and val.strip() in WEB_RESTORER_MAP:
            self.state.audio_eq.audio_restorer = WEB_RESTORER_MAP[val.strip()]

    def _parse_web_audio_audyssey(self, root: ET.Element) -> None:
        meq = (root.findtext("MultEQ") or "").strip()
        if meq in WEB_MULTEQ_MAP:
            self.state.audio_eq.audyssey_multeq = WEB_MULTEQ_MAP[meq]
        deq = _parse_web_bool(root.findtext("DynamicEQ"))
        if deq is not None:
            self.state.audio_eq.dynamic_eq = deq
        ref = (root.findtext("ReferenceLevelOffset") or "").strip()
        if ref in REF_LEVEL_OFFSET_MAP:
            self.state.audio_eq.ref_level_offset = REF_LEVEL_OFFSET_MAP[ref]
        dvol = (root.findtext("DynamicVolume") or "").strip()
        if dvol in WEB_DYNAMIC_VOLUME_MAP:
            self.state.audio_eq.dynamic_volume = WEB_DYNAMIC_VOLUME_MAP[dvol]
        lfc = _parse_web_bool(root.findtext("AudysseyLFC"))
        if lfc is not None:
            self.state.audio_eq.audyssey_lfc = lfc
        cont = _parse_int(root.findtext("Containmentamount"))
        if cont is not None and 1 <= cont <= 7:
            self.state.audio_eq.audyssey_lfc_containment = cont

    def _parse_web_video_hdmi_setup(self, root: ET.Element) -> None:
        pt = _parse_web_bool(root.findtext("HDMIPassThrough"))
        if pt is not None:
            self.state.video_device.hdmi_passthrough = pt
        ctrl = _parse_web_bool(root.findtext("HDMIControl"))
        if ctrl is not None:
            self.state.video_device.hdmi_control = ctrl
        arc = _parse_web_bool(root.findtext("ARC"))
        if arc is not None:
            self.state.video_device.hdmi_arc = arc

    def _parse_web_video_output(self, root: ET.Element) -> None:
        ho = (root.findtext("HDMIVideoOutput") or "").strip()
        if ho in WEB_HDMI_OUTPUT_MAP:
            self.state.video_device.hdmi_output = WEB_HDMI_OUTPUT_MAP[ho]
        vm = (root.findtext("VideoMode") or "").strip()
        if vm in WEB_VIDEO_MODE_MAP:
            self.state.video_device.video_mode = WEB_VIDEO_MODE_MAP[vm]
        up = _parse_web_bool(root.findtext("HDMIUpscaler"))
        if up is not None:
            self.state.video_device.hdmi_upscaler = up

    def _parse_web_general_eco(self, root: ET.Element) -> None:
        mode = (root.findtext("Mode") or "").strip()
        if mode in WEB_ECO_MODE_MAP:
            self.state.video_device.eco_mode = WEB_ECO_MODE_MAP[mode]

    def _parse_web_general_dimmer(self, root: ET.Element) -> None:
        dim = (root.findtext("Dimmer") or "").strip()
        if dim in WEB_DIMMER_MAP:
            self.state.video_device.dimmer = WEB_DIMMER_MAP[dim]

    def _parse_web_general_info(self, root: ET.Element) -> None:
        fw = _clean_signal_value(root.findtext("./Firmware/Version"))
        if fw:
            self.state.device.firmware_version = fw
        sr = _clean_signal_value(root.findtext("./Audio/SampleRate"))
        if sr:
            self.state.signal_info.audio_sample_rate = sr
        fmt = _clean_signal_value(root.findtext("./Audio/Format"))
        if fmt:
            self.state.signal_info.audio_format = fmt

    def _parse_web_general_auto_standby(self, root: ET.Element) -> None:
        mz = (root.findtext("MainZone") or "").strip()
        if mz in WEB_AUTO_STANDBY_MAIN_MAP:
            self.state.video_device.auto_standby_main = WEB_AUTO_STANDBY_MAIN_MAP[mz]

    # ------------------------------------------------------------------
    # Legacy AppCommand.xml / AppCommand0300.xml parsers (port 8080)
    # ------------------------------------------------------------------

    def _parse_app_command_response(
        self, root: ET.Element, *, sent_commands: list[str] | None = None
    ) -> None:
        """Parse an `<rx>` response from `/goform/AppCommand.xml`."""
        cmds = root.findall("./cmd")
        use_positional = sent_commands is not None and len(cmds) == len(sent_commands)

        for idx, cmd in enumerate(cmds):
            cmd_name = sent_commands[idx] if use_positional and sent_commands else None

            friendly = cmd.findtext("friendlyname")
            if friendly and friendly.strip():
                self.state.device.friendly_name = friendly.strip()

            func_rename = cmd.find("functionrename")
            if func_rename is not None:
                self._parse_function_rename(func_rename)
            elif (cmd.findtext("ret") or "").strip() == "GetRenameSource":
                self._parse_function_rename(cmd)

            func_delete = cmd.find("functiondelete")
            if func_delete is not None:
                self._parse_function_delete(func_delete)
            elif (cmd.findtext("ret") or "").strip() == "GetDeletedSource":
                self._parse_function_delete(cmd)

            for zone_idx in (1, 2, 3):
                z_el = cmd.find(f"zone{zone_idx}")
                if z_el is None:
                    continue
                zone = self.state.zones[zone_idx]

                power_text = z_el.findtext("power")
                if power_text is not None:
                    parsed_power = _parse_on_off(power_text)
                    if parsed_power is not None:
                        zone.power = parsed_power
                        if zone_idx == 1 and parsed_power:
                            self.state.system_power = True

                source_text = z_el.findtext("source")
                if source_text and source_text.strip():
                    code = _normalize_source_code(source_text)
                    zone.source_code = code
                    if code != "SOURCE" and code not in self.state.sources:
                        self.state.sources[code] = source_text.strip()

                vol_el = z_el.find("volume")
                if vol_el is None and (
                    z_el.find("value") is not None or z_el.find("dispvalue") is not None
                ):
                    vol_el = z_el
                if vol_el is not None:
                    disp = vol_el.findtext("dispvalue")
                    val_text = vol_el.findtext("value") or (
                        vol_el.text if vol_el is not z_el and disp is None else None
                    )
                    raw_vol = decode_denon_volume(val_text or "")
                    if raw_vol is not None:
                        zone.volume_raw = raw_vol
                    elif disp:
                        raw_vol = decode_denon_volume(disp)
                        if raw_vol is not None:
                            zone.volume_raw = raw_vol
                    limit_text = vol_el.findtext("limit")
                    if limit_text:
                        limit_vol = decode_denon_volume(limit_text)
                        if limit_vol is not None and limit_vol > 0:
                            zone.max_volume_raw = limit_vol

                mute_text = z_el.findtext("mute")
                if mute_text is not None:
                    parsed_mute = _parse_on_off(mute_text)
                    if parsed_mute is not None:
                        zone.muted = parsed_mute

                if len(z_el) == 0 and z_el.text and z_el.text.strip():
                    direct = z_el.text.strip()
                    if cmd_name == "GetAllZonePowerStatus":
                        parsed_power = _parse_on_off(direct)
                        if parsed_power is not None:
                            zone.power = parsed_power
                            if zone_idx == 1 and parsed_power:
                                self.state.system_power = True
                    elif cmd_name == "GetAllZoneMuteStatus":
                        parsed_mute = _parse_on_off(direct)
                        if parsed_mute is not None:
                            zone.muted = parsed_mute
                    elif cmd_name == "GetAllZoneSource":
                        code = _normalize_source_code(direct)
                        zone.source_code = code
                        if code != "SOURCE" and code not in self.state.sources:
                            self.state.sources[code] = direct
                    elif cmd_name is None:
                        parsed_flag = _parse_on_off(direct)
                        if parsed_flag is not None:
                            if zone.power is None:
                                zone.power = parsed_flag
                                if zone_idx == 1 and parsed_flag:
                                    self.state.system_power = True
                        elif not direct.isdigit():
                            code = _normalize_source_code(direct)
                            zone.source_code = code
                            if code != "SOURCE" and code not in self.state.sources:
                                self.state.sources[code] = direct

            surround = cmd.findtext("surround")
            if surround and surround.strip():
                raw_mode = surround.strip()
                self.state.zones[1].sound_mode = SOUND_MODES.get(raw_mode.upper(), raw_mode)

            eco = cmd.findtext("ecomode") or cmd.findtext("eco")
            if eco and eco.strip().upper() in ECO_MODE_MAP:
                self.state.video_device.eco_mode = ECO_MODE_MAP[eco.strip().upper()]

            dim = cmd.findtext("dimmer") or cmd.findtext("dim")
            if dim:
                dim_key = dim.strip().upper()
                dim_aliases = {
                    "BRIGHT": "BRI",
                    "BRI": "BRI",
                    "DIM": "DIM",
                    "DARK": "DAR",
                    "DAR": "DAR",
                    "OFF": "OFF",
                }
                mapped = dim_aliases.get(dim_key)
                if mapped in DIMMER_MAP:
                    self.state.video_device.dimmer = DIMMER_MAP[mapped]

    def _parse_function_rename(self, container: ET.Element) -> None:
        """Parse `<functionrename>` across all Denon XML firmware layouts."""
        entries: list[ET.Element] = []
        for child in container:
            if child.find("name") is not None:
                entries.append(child)
            else:
                for sub in child:
                    if sub.find("name") is not None:
                        entries.append(sub)

        for item in entries:
            orig = item.findtext("name")
            renamed = item.findtext("rename")
            if not orig or not orig.strip():
                continue
            code = _normalize_source_code(orig)
            label = (
                renamed.strip()
                if renamed and renamed.strip()
                else self.state.sources.get(code, orig.strip())
            )
            self.state.sources[code] = label

    def _parse_function_delete(self, container: ET.Element) -> None:
        """Parse `<functiondelete>` across all Denon XML firmware layouts."""
        deleted: set[str] = set()
        entries: list[ET.Element] = []
        flat_tags: list[ET.Element] = []

        for child in container:
            if child.tag == "ret":
                continue
            if child.find("name") is not None:
                entries.append(child)
            elif len(child) > 0:
                for sub in child:
                    if sub.find("name") is not None:
                        entries.append(sub)
            else:
                flat_tags.append(child)

        for entry in entries:
            name = entry.findtext("name")
            if not name or not name.strip():
                continue
            code = _normalize_source_code(name)
            use_text = entry.findtext("use")
            del_text = entry.findtext("delete")
            if use_text is not None:
                if use_text.strip().upper() in ("0", "FALSE", "DEL", "OFF"):
                    deleted.add(code)
            elif del_text is not None:
                if del_text.strip().upper() in ("1", "TRUE", "DEL", "ON"):
                    deleted.add(code)

        for tag in flat_tags:
            val = (tag.text or "").strip().upper()
            if val in ("0", "DEL"):
                deleted.add(_normalize_source_code(tag.tag))

        self.state.deleted_sources = deleted

    def _parse_app_command_0300_response(self, root: ET.Element) -> None:
        """Parse `<rx>` response from `/goform/AppCommand0300.xml`."""
        for cmd in root.findall("./cmd"):
            name = (cmd.findtext("name") or "").strip()
            params: dict[str, str] = {}
            for param in cmd.findall(".//param"):
                pname = param.attrib.get("name", "").strip().lower()
                if pname:
                    params[pname] = (param.text or "").strip()

            if name == "GetAudioInfo" or any(
                k in params for k in ("format", "fs", "sigchannel", "inputmode")
            ):
                if "inputmode" in params:
                    self.state.signal_info.audio_input_mode = _clean_signal_value(
                        params["inputmode"]
                    )
                if "format" in params:
                    self.state.signal_info.audio_format = _clean_signal_value(params["format"])
                if "fs" in params:
                    self.state.signal_info.audio_sample_rate = _clean_signal_value(params["fs"])
                if "sigchannel" in params:
                    self.state.signal_info.audio_input_signal = _clean_signal_value(
                        params["sigchannel"]
                    )

            if name == "GetVideoInfo" or any(
                k in params for k in ("inputres", "outputres", "colorspace", "hdr")
            ):
                if "inputres" in params:
                    self.state.signal_info.video_input_resolution = _clean_signal_value(
                        params["inputres"]
                    )
                if "outputres" in params:
                    self.state.signal_info.video_output_resolution = _clean_signal_value(
                        params["outputres"]
                    )
                if "colorspace" in params:
                    self.state.signal_info.video_color_space = _clean_signal_value(
                        params["colorspace"]
                    )
                if "hdr" in params:
                    self.state.signal_info.video_hdr = _clean_signal_value(params["hdr"])

    # ------------------------------------------------------------------
    # High-level AVR/AVC-X3800H control methods
    # ------------------------------------------------------------------

    async def async_set_zone_power(self, zone: int, on: bool) -> None:
        """Turn a zone (1, 2, or 3) on or off."""
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")
        if self.use_telnet and self.state.telnet_connected:
            cmd = ("ZMON" if on else "ZMOFF") if zone == 1 else f"Z{zone}{'ON' if on else 'OFF'}"
            await self.async_send_command(cmd)
        elif self._use_web_control:
            tag = _WEB_ZONE_TAGS[zone]
            val = "1" if on else "3"
            await self._web_set_xml(WEB_GLOBALS_SET, 4, f"<{tag}><Power>{val}</Power></{tag}>")
        else:
            cmd = ("ZMON" if on else "ZMOFF") if zone == 1 else f"Z{zone}{'ON' if on else 'OFF'}"
            await self.async_send_command(cmd)
        self.state.zones[zone].power = on
        if zone == 1:
            self.state.system_power = on
        self._notify_callbacks()

    async def async_set_system_standby(self) -> None:
        """Put the entire receiver into standby."""
        if self.use_telnet and self.state.telnet_connected or not self._use_web_control:
            await self.async_send_command("PWSTANDBY")
        else:
            await self._web_set_xml(WEB_GLOBALS_SET, 4, "<MainZone><Power>3</Power></MainZone>")
        self.state.system_power = False
        self.state.zones[1].power = False
        self._notify_callbacks()

    async def async_set_zone_volume_raw(self, zone: int, raw_volume: float) -> None:
        """Set zone volume using raw Denon scale (0.0..98.0)."""
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")
        clamped = max(0.0, min(DEFAULT_MAX_VOLUME, round(raw_volume * 2) / 2))
        if self.use_telnet and self.state.telnet_connected:
            if zone == 1:
                await self.async_send_command(f"MV{encode_denon_volume(clamped, allow_half_step=True)}")
            else:
                await self.async_send_command(
                    f"Z{zone}{encode_denon_volume(clamped, allow_half_step=False)}"
                )
        elif self._use_web_control:
            tag = _WEB_ZONE_TAGS[zone]
            tenths = int(round(clamped * 10))
            await self._web_set_xml(WEB_GLOBALS_SET, 12, f"<{tag}><Volume>{tenths}</Volume></{tag}>")
        else:
            if zone == 1:
                await self.async_send_command(f"MV{encode_denon_volume(clamped, allow_half_step=True)}")
            else:
                await self.async_send_command(
                    f"Z{zone}{encode_denon_volume(clamped, allow_half_step=False)}"
                )
        self.state.zones[zone].volume_raw = clamped
        self._notify_callbacks()

    async def async_set_zone_volume(self, zone: int, volume_level: float) -> None:
        """Set zone volume using normalized Home Assistant 0.0..1.0 scale."""
        if zone not in self.state.zones:
            raise DenonCommandError(f"Unsupported zone: {zone}")
        max_vol = self.state.zones[zone].max_volume_raw or DEFAULT_MAX_VOLUME
        clamped = max(0.0, min(1.0, volume_level))
        await self.async_set_zone_volume_raw(zone, clamped * max_vol)

    async def async_volume_up(self, zone: int) -> None:
        """Step zone volume up."""
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")
        if self.use_telnet and self.state.telnet_connected or not self._use_web_control:
            await self.async_send_command("MVUP" if zone == 1 else f"Z{zone}UP")
        else:
            cur = self.state.zones[zone].volume_raw or 0.0
            await self.async_set_zone_volume_raw(zone, cur + (0.5 if zone == 1 else 1.0))

    async def async_volume_down(self, zone: int) -> None:
        """Step zone volume down."""
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")
        if self.use_telnet and self.state.telnet_connected or not self._use_web_control:
            await self.async_send_command("MVDOWN" if zone == 1 else f"Z{zone}DOWN")
        else:
            cur = self.state.zones[zone].volume_raw or 0.0
            await self.async_set_zone_volume_raw(zone, cur - (0.5 if zone == 1 else 1.0))

    async def async_set_zone_mute(self, zone: int, muted: bool) -> None:
        """Mute or unmute a zone."""
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")
        if self.use_telnet and self.state.telnet_connected:
            suffix = "ON" if muted else "OFF"
            await self.async_send_command(f"MU{suffix}" if zone == 1 else f"Z{zone}MU{suffix}")
        elif self._use_web_control:
            tag = _WEB_ZONE_TAGS[zone]
            val = "1" if muted else "2"
            await self._web_set_xml(WEB_GLOBALS_SET, 12, f"<{tag}><Mute>{val}</Mute></{tag}>")
        else:
            suffix = "ON" if muted else "OFF"
            await self.async_send_command(f"MU{suffix}" if zone == 1 else f"Z{zone}MU{suffix}")
        self.state.zones[zone].muted = muted
        self._notify_callbacks()

    async def async_select_source(self, zone: int, source: str) -> None:
        """Select input source by Web Control label/index or Denon Telnet protocol code."""
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")

        if self._use_web_control:
            web_idx = self.state.web_source_index_for_label(zone, source)
            if web_idx is not None:
                await self._web_set_xml(
                    WEB_GLOBALS_SET, 7, f'<Source zone="{zone}" index="{web_idx}"></Source>'
                )
                self.state.zones[zone].source_index = web_idx
                self._notify_callbacks()
                return

        code = _normalize_source_code(source)
        await self.async_send_command(f"SI{code}" if zone == 1 else f"Z{zone}{code}")
        self.state.zones[zone].source_code = code
        self._notify_callbacks()

    async def async_select_sound_mode(self, mode: str) -> None:
        """Select Main Zone surround / sound mode."""
        if self._use_web_control and self.state.zones[1].web_sound_modes:
            for idx, label in self.state.zones[1].web_sound_modes.items():
                if label.lower() == mode.strip().lower() or idx == mode.strip():
                    await self._web_set_xml(WEB_CONTROL_SET, 4, f"<SoundMode>{idx}</SoundMode>")
                    self.state.zones[1].sound_mode = label
                    self._notify_callbacks()
                    return
        await self.async_send_command(f"MS{mode.strip().upper()}")

    async def async_set_speaker_preset(self, option: str) -> None:
        """Switch between Speaker Preset 1 and Preset 2."""
        code = SPEAKER_PRESET_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid speaker preset: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(WEB_OPTION_SET, 13, f"<SpeakerPreset>{code}</SpeakerPreset>")
        else:
            await self.async_send_command(f"SPPR {code}")
        self.state.audio_eq.speaker_preset = option
        self._notify_callbacks()

    async def async_set_audyssey_multeq(self, option: str) -> None:
        """Set Audyssey MultEQ XT32 curve."""
        if option not in AUDYSSEY_MULTEQ_REVERSE:
            raise DenonCommandError(f"Invalid Audyssey MultEQ mode: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_AUDIO_SET, 9, f"<MultEQ>{WEB_MULTEQ_REVERSE[option]}</MultEQ>"
            )
        else:
            await self.async_send_command(f"PSMULTEQ:{AUDYSSEY_MULTEQ_REVERSE[option]}")
        self.state.audio_eq.audyssey_multeq = option
        self._notify_callbacks()

    async def async_set_dirac_filter(self, option: str) -> None:
        """Select Dirac Live filter slot (1-3) or OFF."""
        if option not in DIRAC_FILTER_REVERSE:
            raise DenonCommandError(f"Invalid Dirac filter option: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_OPTION_SET, 7, f"<Value>{WEB_DIRAC_REVERSE[option]}</Value>"
            )
        else:
            await self.async_send_command(f"PSDIRAC {DIRAC_FILTER_REVERSE[option]}")
        self.state.audio_eq.dirac_filter = option
        self._notify_callbacks()

    async def async_set_dynamic_eq(self, enabled: bool) -> None:
        """Enable or disable Audyssey Dynamic EQ."""
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_AUDIO_SET, 9, f"<DynamicEQ>{'1' if enabled else '2'}</DynamicEQ>"
            )
        else:
            await self.async_send_command(f"PSDYNEQ {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.dynamic_eq = enabled
        self._notify_callbacks()

    async def async_set_dynamic_volume(self, option: str) -> None:
        """Set Audyssey Dynamic Volume level."""
        if option not in DYNAMIC_VOLUME_REVERSE:
            raise DenonCommandError(f"Invalid Dynamic Volume option: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_AUDIO_SET, 9, f"<DynamicVolume>{WEB_DYNAMIC_VOLUME_REVERSE[option]}</DynamicVolume>"
            )
        else:
            await self.async_send_command(f"PSDYNVOL {DYNAMIC_VOLUME_REVERSE[option]}")
        self.state.audio_eq.dynamic_volume = option
        self._notify_callbacks()

    async def async_set_ref_level_offset(self, option: str) -> None:
        """Set Audyssey Reference Level Offset (0/5/10/15 dB)."""
        code = REF_LEVEL_OFFSET_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Reference Level Offset: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_AUDIO_SET, 9, f"<ReferenceLevelOffset>{code}</ReferenceLevelOffset>"
            )
        else:
            await self.async_send_command(f"PSREFLEV {code}")
        self.state.audio_eq.ref_level_offset = option
        self._notify_callbacks()

    async def async_set_audyssey_lfc(self, enabled: bool) -> None:
        """Enable or disable Audyssey LFC."""
        await self._web_set_xml(
            WEB_AUDIO_SET, 9, f"<AudysseyLFC>{'1' if enabled else '2'}</AudysseyLFC>"
        )
        self.state.audio_eq.audyssey_lfc = enabled
        self._notify_callbacks()

    async def async_set_audyssey_lfc_containment(self, amount: int) -> None:
        """Set Audyssey LFC Containment Amount (1..7)."""
        clamped = max(1, min(7, int(amount)))
        await self._web_set_xml(
            WEB_AUDIO_SET, 9, f"<Containmentamount>{clamped}</Containmentamount>"
        )
        self.state.audio_eq.audyssey_lfc_containment = clamped
        self._notify_callbacks()

    async def async_set_cinema_eq(self, enabled: bool) -> None:
        """Enable or disable Cinema EQ."""
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_AUDIO_SET, 4, f"<CinemaEQ>{'1' if enabled else '2'}</CinemaEQ>"
            )
        else:
            await self.async_send_command(f"PSCINEMA EQ.{'ON' if enabled else 'OFF'}")
        self.state.audio_eq.cinema_eq = enabled
        self._notify_callbacks()

    async def async_set_loudness_management(self, enabled: bool) -> None:
        """Enable or disable Loudness Management."""
        await self._web_set_xml(
            WEB_AUDIO_SET, 4, f"<LoudnessManagement>{'1' if enabled else '2'}</LoudnessManagement>"
        )
        self.state.audio_eq.loudness_management = enabled
        self._notify_callbacks()

    async def async_set_speaker_virtualizer(self, enabled: bool) -> None:
        """Enable or disable Speaker Virtualizer."""
        await self._web_set_xml(
            WEB_AUDIO_SET, 4, f"<SpeakerVirtualizer>{'1' if enabled else '2'}</SpeakerVirtualizer>"
        )
        self.state.audio_eq.speaker_virtualizer = enabled
        self._notify_callbacks()

    async def async_set_dialogue_enhancer(self, option: str) -> None:
        """Set Dialogue Enhancer level."""
        if option not in DIALOGUE_ENHANCER_REVERSE:
            raise DenonCommandError(f"Invalid Dialogue Enhancer option: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_OPTION_SET,
                2,
                f"<DialogEnhancer>{WEB_DIALOGUE_ENHANCER_REVERSE[option]}</DialogEnhancer>",
            )
        else:
            await self.async_send_command(f"PSDEH {DIALOGUE_ENHANCER_REVERSE[option]}")
        self.state.audio_eq.dialogue_enhancer = option
        self._notify_callbacks()

    async def async_set_dialog_level_adjust(self, enabled: bool) -> None:
        """Enable or disable Dialog Level Adjust."""
        await self.async_send_command(f"PSDIL {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.dialog_level_adjust = enabled
        self._notify_callbacks()

    async def async_set_dialog_level_db(self, db_value: float) -> None:
        """Set Dialog Level trim (-12.0..+12.0 dB)."""
        encoded = encode_denon_trim_db(db_value)
        await self.async_send_command(f"PSDIL {encoded}")
        self.state.audio_eq.dialog_level_db = db_value
        self._notify_callbacks()

    async def async_set_audio_restorer(self, option: str) -> None:
        """Set Compressed Audio Restorer level."""
        if option not in RESTORER_REVERSE:
            raise DenonCommandError(f"Invalid Audio Restorer option: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_AUDIO_SET, 5, f"<Restorer>{WEB_RESTORER_REVERSE[option]}</Restorer>"
            )
        else:
            await self.async_send_command(f"PSRSTR {RESTORER_REVERSE[option]}")
        self.state.audio_eq.audio_restorer = option
        self._notify_callbacks()

    async def async_set_tone_control(self, enabled: bool) -> None:
        """Enable or disable Tone Control."""
        await self._web_set_xml(
            WEB_OPTION_SET, 4, f"<Control>{'1' if enabled else '2'}</Control>"
        )
        self.state.audio_eq.tone_control = enabled
        self._notify_callbacks()

    async def async_set_bass_db(self, db_value: float) -> None:
        """Set Bass (-6..+6 dB)."""
        clamped = max(-6, min(6, int(round(db_value))))
        await self._web_set_xml(WEB_OPTION_SET, 4, f"<Bass>{clamped}</Bass>")
        self.state.audio_eq.bass_db = float(clamped)
        self._notify_callbacks()

    async def async_set_treble_db(self, db_value: float) -> None:
        """Set Treble (-6..+6 dB)."""
        clamped = max(-6, min(6, int(round(db_value))))
        await self._web_set_xml(WEB_OPTION_SET, 4, f"<Treble>{clamped}</Treble>")
        self.state.audio_eq.treble_db = float(clamped)
        self._notify_callbacks()

    async def async_set_balance(self, value: int) -> None:
        """Set Left/Right Balance (-12..+12)."""
        clamped = max(-12, min(12, int(round(value))))
        await self._web_set_xml(WEB_OPTION_SET, 5, f"<Balance>{clamped}</Balance>")
        self.state.audio_eq.balance = clamped
        self._notify_callbacks()

    async def async_set_subwoofer_level_adjust(self, enabled: bool) -> None:
        """Enable or disable global Subwoofer Level Adjust."""
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_OPTION_SET, 6, f"<Enable>{'1' if enabled else '2'}</Enable>"
            )
        else:
            await self.async_send_command(f"PSSWL {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.subwoofer_level_adjust = enabled
        self._notify_callbacks()

    async def async_set_subwoofer_global_level_db(self, db_value: float) -> None:
        """Set global Subwoofer Level Adjust offset (-12.0..+12.0 dB)."""
        clamped = max(-12.0, min(12.0, round(db_value * 2) / 2))
        await self._web_set_xml(
            WEB_OPTION_SET, 6, f"<Level>{int(round(clamped * 10))}</Level>"
        )
        self.state.audio_eq.subwoofer_global_level_db = clamped
        self._notify_callbacks()

    async def async_set_subwoofer_level_db(self, sub_index: int, db_value: float) -> None:
        """Set independent Subwoofer 1..4 channel trim (-12.0..+12.0 dB)."""
        chan = SUBWOOFER_CHANNELS.get(sub_index)
        if chan is None:
            raise DenonCommandError(f"Invalid subwoofer index: {sub_index} (must be 1..4)")
        clamped = max(-12.0, min(12.0, round(db_value * 2) / 2))
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            web_idx = WEB_SUBWOOFER_CHANNEL_INDICES[sub_index]
            tenths = int(round(clamped * 10))
            await self._web_set_xml(
                WEB_OPTION_SET, 3, f'<Speaker index="{web_idx}">{tenths}</Speaker>'
            )
        else:
            encoded = encode_denon_trim_db(clamped)
            await self.async_send_command(f"CV{chan} {encoded}")
        self.state.audio_eq.subwoofer_levels_db[sub_index] = clamped
        self._notify_callbacks()

    async def async_set_center_level_db(self, db_value: float) -> None:
        """Set Center channel level trim (-12.0..+12.0 dB)."""
        clamped = max(-12.0, min(12.0, round(db_value * 2) / 2))
        if self._use_web_control:
            tenths = int(round(clamped * 10))
            await self._web_set_xml(
                WEB_OPTION_SET,
                3,
                f'<Speaker index="{WEB_CHANNEL_INDEX_CENTER}">{tenths}</Speaker>',
            )
        else:
            await self.async_send_command(f"CVC {encode_denon_trim_db(clamped)}")
        self.state.audio_eq.center_level_db = clamped
        self._notify_callbacks()

    async def async_reset_channel_levels(self) -> None:
        """Reset all channel level trims to default."""
        if self._use_web_control:
            await self._web_set_xml(WEB_OPTION_SET, 3, "<Reset></Reset>")
        else:
            await self.async_send_command("CVZRL")

    async def async_set_auto_lip_sync(self, enabled: bool) -> None:
        """Enable or disable Auto Lip Sync."""
        await self._web_set_xml(
            WEB_OPTION_SET, 8, f"<AutoLipSync>{'1' if enabled else '2'}</AutoLipSync>"
        )
        self.state.audio_eq.auto_lip_sync = enabled
        self._notify_callbacks()

    async def async_set_audio_delay_ms(self, delay_ms: int) -> None:
        """Set Audio Delay (0..500 ms)."""
        clamped = max(0, min(500, int(round(delay_ms))))
        await self._web_set_xml(WEB_OPTION_SET, 8, f"<Adjust>{clamped}</Adjust>")
        self.state.audio_eq.audio_delay_ms = clamped
        self._notify_callbacks()

    async def async_set_tactile_transducer(self, enabled: bool) -> None:
        """Enable or disable Tactile Transducer output (X3800H)."""
        await self._web_set_xml(
            WEB_OPTION_SET, 9, f"<TactileTransducer>{'1' if enabled else '2'}</TactileTransducer>"
        )
        self.state.audio_eq.tactile_transducer = enabled
        self._notify_callbacks()

    async def async_set_tactile_transducer_level_db(self, db_value: float) -> None:
        """Set Tactile Transducer level (-12.0..+12.0 dB)."""
        clamped = max(-12.0, min(12.0, round(db_value * 2) / 2))
        await self._web_set_xml(
            WEB_OPTION_SET, 9, f"<Level>{int(round(clamped * 10))}</Level>"
        )
        self.state.audio_eq.tactile_transducer_level_db = clamped
        self._notify_callbacks()

    async def async_set_all_zone_stereo(self, enabled: bool) -> None:
        """Start or stop All Zone Stereo."""
        await self._web_set_xml(
            WEB_OPTION_SET, 11, f"<Enable>{'1' if enabled else '2'}</Enable>"
        )
        self.state.audio_eq.all_zone_stereo = enabled
        self._notify_callbacks()

    async def async_set_bt_transmitter_output(self, option: str) -> None:
        """Set Bluetooth Transmitter output mode."""
        code = WEB_BT_OUTPUT_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Bluetooth Transmitter output: {option}")
        await self._web_set_xml(WEB_OPTION_SET, 12, f"<Output>{code}</Output>")
        self.state.audio_eq.bluetooth_transmitter_output = option
        self._notify_callbacks()

    async def async_set_bt_transmitter_level_db(self, db_value: float) -> None:
        """Set Bluetooth Transmitter level (-50..+10 dB)."""
        clamped = max(-50, min(10, int(round(db_value))))
        await self._web_set_xml(WEB_OPTION_SET, 12, f"<Level>{clamped}</Level>")
        self.state.audio_eq.bluetooth_transmitter_level_db = float(clamped)
        self._notify_callbacks()

    async def async_set_channel_level_monitoring(self, enabled: bool) -> None:
        """Enable or disable Channel Level Monitoring."""
        await self._web_set_xml(
            WEB_OPTION_SET,
            14,
            f"<ChannelLevelMonitoring>{'1' if enabled else '2'}</ChannelLevelMonitoring>",
        )
        self.state.audio_eq.channel_level_monitoring = enabled
        self._notify_callbacks()

    async def async_set_hdmi_output(self, option: str) -> None:
        """Set HDMI Monitor Output (Auto / Monitor 1 / Monitor 2)."""
        if option not in HDMI_OUTPUT_REVERSE:
            raise DenonCommandError(f"Invalid HDMI output option: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_VIDEO_SET,
                4,
                f"<HDMIVideoOutput>{WEB_HDMI_OUTPUT_REVERSE[option]}</HDMIVideoOutput>",
            )
        else:
            await self.async_send_command(f"VSMONI{HDMI_OUTPUT_REVERSE[option]}")
        self.state.video_device.hdmi_output = option
        self._notify_callbacks()

    async def async_set_video_mode(self, option: str) -> None:
        """Set HDMI Video Mode (Auto / Game / Movie / Bypass)."""
        code = WEB_VIDEO_MODE_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Video Mode: {option}")
        await self._web_set_xml(WEB_VIDEO_SET, 4, f"<VideoMode>{code}</VideoMode>")
        self.state.video_device.video_mode = option
        self._notify_callbacks()

    async def async_set_hdmi_upscaler(self, enabled: bool) -> None:
        """Enable or disable HDMI Upscaler."""
        await self._web_set_xml(
            WEB_VIDEO_SET, 4, f"<HDMIUpscaler>{'1' if enabled else '2'}</HDMIUpscaler>"
        )
        self.state.video_device.hdmi_upscaler = enabled
        self._notify_callbacks()

    async def async_set_hdmi_passthrough(self, enabled: bool) -> None:
        """Enable or disable HDMI PassThrough."""
        await self._web_set_xml(
            WEB_VIDEO_SET, 3, f"<HDMIPassThrough>{'1' if enabled else '2'}</HDMIPassThrough>"
        )
        self.state.video_device.hdmi_passthrough = enabled
        self._notify_callbacks()

    async def async_set_hdmi_control(self, enabled: bool) -> None:
        """Enable or disable HDMI Control (CEC)."""
        await self._web_set_xml(
            WEB_VIDEO_SET, 3, f"<HDMIControl>{'1' if enabled else '2'}</HDMIControl>"
        )
        self.state.video_device.hdmi_control = enabled
        self._notify_callbacks()

    async def async_set_hdmi_arc(self, enabled: bool) -> None:
        """Enable or disable HDMI ARC."""
        await self._web_set_xml(WEB_VIDEO_SET, 3, f"<ARC>{'1' if enabled else '2'}</ARC>")
        self.state.video_device.hdmi_arc = enabled
        self._notify_callbacks()

    async def async_set_eco_mode(self, option: str) -> None:
        """Set Eco Mode (On / Auto / Off)."""
        if option not in ECO_MODE_REVERSE:
            raise DenonCommandError(f"Invalid Eco Mode option: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_GENERAL_SET, 3, f"<Mode>{WEB_ECO_MODE_REVERSE[option]}</Mode>"
            )
        else:
            await self.async_send_command(f"ECO{ECO_MODE_REVERSE[option]}")
        self.state.video_device.eco_mode = option
        self._notify_callbacks()

    async def async_set_dimmer(self, option: str) -> None:
        """Set front panel display dimmer."""
        if option not in DIMMER_REVERSE:
            raise DenonCommandError(f"Invalid Dimmer option: {option}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            await self._web_set_xml(
                WEB_GENERAL_SET, 10, f"<Dimmer>{WEB_DIMMER_REVERSE[option]}</Dimmer>"
            )
        else:
            await self.async_send_command(f"DIM {DIMMER_REVERSE[option]}")
        self.state.video_device.dimmer = option
        self._notify_callbacks()

    async def async_set_auto_standby_main(self, option: str) -> None:
        """Set Main Zone Auto Standby timer."""
        code = WEB_AUTO_STANDBY_MAIN_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Auto Standby option: {option}")
        await self._web_set_xml(
            WEB_GENERAL_SET, 17, f"<AutoStandby><MainZone>{code}</MainZone></AutoStandby>"
        )
        self.state.video_device.auto_standby_main = option
        self._notify_callbacks()

    async def async_set_setup_lock(self, enabled: bool) -> None:
        """Enable or disable Setup Lock."""
        await self._web_set_xml(
            WEB_GLOBALS_SET, 8, f"<SetupLock>{'1' if enabled else '2'}</SetupLock>"
        )
        self.state.video_device.setup_lock = enabled
        self._notify_callbacks()

    async def async_set_sleep_timer(self, zone: int, minutes: int) -> None:
        """Set Sleep Timer (0..120 minutes, 0 = Off) for a zone."""
        c_type = _WEB_CONTROL_ZONE_TYPES.get(zone)
        if c_type is None:
            raise DenonCommandError(f"Unsupported zone: {zone}")
        clamped = max(0, min(120, int(round(minutes))))
        if self._use_web_control:
            await self._web_set_xml(WEB_CONTROL_SET, c_type, f"<SleepTimer>{clamped}</SleepTimer>")
        else:
            prefix = "SLP" if zone == 1 else f"Z{zone}SLP"
            val = "OFF" if clamped == 0 else f"{clamped:03d}"
            await self.async_send_command(f"{prefix}{val}")
        self.state.zones[zone].sleep_timer_min = clamped
        self._notify_callbacks()

    async def async_select_quick_select(self, zone: int, slot: int) -> None:
        """Trigger Quick Select 1..4 for Main Zone, Zone 2, or Zone 3."""
        if slot not in (1, 2, 3, 4):
            raise DenonCommandError(f"Quick Select slot must be 1..4, got {slot}")
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")
        if self._use_web_control and not (self.use_telnet and self.state.telnet_connected):
            c_type = _WEB_CONTROL_ZONE_TYPES[zone]
            await self._web_set_xml(WEB_CONTROL_SET, c_type, f"<QuickSelect>{slot}</QuickSelect>")
        elif zone == 1:
            await self.async_send_command(f"MSQUICK{slot}")
        else:
            await self.async_send_command(f"Z{zone}QUICK{slot}")
