"""Async Telnet (port 23) + HTTP AppCommand (port 8080) client for Denon AVR-X3800H."""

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


class DenonX3800HClient:
    """Direct Telnet + HTTP AppCommand client for the Denon AVR-X3800H."""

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

        self.state = ReceiverState(
            telnet_enabled=use_telnet,
            show_all_sources=show_all_sources,
        )
        self._callbacks: list[StateCallback] = []

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._telnet_task: asyncio.Task[None] | None = None
        self._closing = False
        self._send_lock = asyncio.Lock()
        self._last_command_ts: float = 0.0

    @property
    def base_url(self) -> str:
        """Return base HTTP(S) URL for the receiver."""
        scheme = "https" if self.use_https else "http"
        return f"{scheme}://{self.host}:{self.http_port}"

    @property
    def telnet_connected(self) -> bool:
        """Return True if the persistent Telnet stream is connected."""
        return self.state.telnet_connected

    def register_callback(self, callback: StateCallback) -> Callable[[], None]:
        """Register a listener invoked whenever receiver state changes via Telnet."""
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
            import aiohttp  # Lazy import so unit tests run without aiohttp installed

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
                _LOGGER.info("Connected Telnet to Denon AVR-X3800H at %s:%s", self.host, self.telnet_port)
                self._notify_callbacks()

                # Query full live state after connecting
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
                raise DenonConnectionError(f"Failed sending Telnet command '{command}': {err}") from err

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
        """Parse a single Denon Telnet event line and mutate `self.state`.

        Returns True if the line was recognized and applied.
        """
        msg = line.strip()
        if not msg:
            return False

        self.state.last_telnet_event = msg

        # System & Main Zone Power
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

        # Main Zone Volume & Max Volume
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

        # Main Zone Mute
        if msg == "MUON":
            self.state.zones[1].muted = True
            return True
        if msg == "MUOFF":
            self.state.zones[1].muted = False
            return True

        # Main Zone Input Source
        if msg.startswith("SI"):
            source = msg[2:].strip()
            if source and source != "?":
                code = _normalize_source_code(source)
                self.state.zones[1].source_code = code
                if code not in self.state.sources:
                    self.state.sources[code] = source
                return True
            return False

        # Main Zone Surround / Sound Mode (ignore MSQUICK* triggers)
        if msg.startswith("MS") and not msg.startswith("MSQUICK"):
            mode = msg[2:].strip()
            if mode and mode != "?":
                self.state.zones[1].sound_mode = SOUND_MODES.get(mode, mode)
                return True
            return False

        # Zone 2 & Zone 3
        if msg.startswith(("Z2", "Z3")):
            return self._parse_secondary_zone(msg)

        # Speaker Preset (X3800H: SPPR 1 / SPPR 2)
        if msg.startswith("SPPR "):
            val = msg[5:].strip()
            if val in SPEAKER_PRESET_MAP:
                self.state.audio_eq.speaker_preset = SPEAKER_PRESET_MAP[val]
                return True
            return False

        # Audyssey MultEQ XT32
        if msg.startswith("PSMULTEQ:"):
            val = msg[len("PSMULTEQ:") :].strip()
            if val in AUDYSSEY_MULTEQ_MAP:
                self.state.audio_eq.audyssey_multeq = AUDYSSEY_MULTEQ_MAP[val]
                return True
            return False

        # Dirac Live Filter Slot (X3800H: PSDIRAC 1/2/3/OFF)
        if msg.startswith("PSDIRAC "):
            val = msg[len("PSDIRAC ") :].strip().upper()
            if val in DIRAC_FILTER_MAP:
                self.state.audio_eq.dirac_filter = DIRAC_FILTER_MAP[val]
                return True
            return False

        # Audyssey Dynamic EQ / Dynamic Volume / Reference Level Offset / Cinema EQ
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

        # Dialogue Enhancer (PSDEH) & Dialog Level Adjust (PSDIL)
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

        # Compressed Audio Restorer
        if msg.startswith("PSRSTR "):
            val = msg[len("PSRSTR ") :].strip().upper()
            if val in RESTORER_MAP:
                self.state.audio_eq.audio_restorer = RESTORER_MAP[val]
                return True
            return False

        # Subwoofer Level Adjust (PSSWL ON/OFF or PSSWL[2-4] <val>)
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

        # Channel Volume trims for Subwoofers 1..4 (CVSW / CVSW2 / CVSW3 / CVSW4)
        if m := _RE_CV_SUB.match(msg):
            chan, val_str = m.group(1), m.group(2).strip()
            sub_idx = 1 if chan == "SW" else int(chan[-1])
            db_val = decode_denon_trim_db(val_str)
            if db_val is not None:
                self.state.audio_eq.subwoofer_levels_db[sub_idx] = db_val
                return True
            return False

        # Video Monitor Out (VSMONIAUTO / VSMONI1 / VSMONI2)
        if msg.startswith("VSMONI"):
            val = msg[len("VSMONI") :].strip().upper()
            if val in HDMI_OUTPUT_MAP:
                self.state.video_device.hdmi_output = HDMI_OUTPUT_MAP[val]
                return True
            return False

        # Eco Mode (ECOON / ECOAUTO / ECOOFF)
        if msg.startswith("ECO"):
            val = msg[len("ECO") :].strip().upper()
            if val in ECO_MODE_MAP:
                self.state.video_device.eco_mode = ECO_MODE_MAP[val]
                return True
            return False

        # Display Dimmer (DIM BRI / DIM DIM / DIM DAR / DIM OFF)
        if msg.startswith("DIM "):
            val = msg[len("DIM ") :].strip().upper()
            if val in DIMMER_MAP:
                self.state.video_device.dimmer = DIMMER_MAP[val]
                return True
            return False

        # Audio Signal Info Push Events
        if msg.startswith("SSINFAISFOR "):
            self.state.signal_info.audio_format = _clean_signal_value(msg[len("SSINFAISFOR ") :])
            return True
        if msg.startswith("SSINFAISFSV "):
            self.state.signal_info.audio_sample_rate = _clean_signal_value(msg[len("SSINFAISFSV ") :])
            return True
        if msg.startswith("SSINFAISSIG "):
            self.state.signal_info.audio_input_signal = _clean_signal_value(msg[len("SSINFAISSIG ") :])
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

        # Ignore non-source Z2/Z3 utility events (QUICK, CS, CV, HPF, PS, FA, ?)
        ignored_prefixes = ("QUICK", "CS", "CV", "HPF", "PS", "FA", "SL", "STBY", "?")
        if not payload or payload.startswith(ignored_prefixes):
            return False

        # Treat remaining payload as the zone's active input source
        code = _normalize_source_code(payload)
        zone.source_code = code
        if code != "SOURCE" and code not in self.state.sources:
            self.state.sources[code] = payload.strip()
        return True

    # ------------------------------------------------------------------
    # HTTP AppCommand / AppCommand0300 / Deviceinfo API
    # ------------------------------------------------------------------

    async def _http_post_xml(self, path: str, xml_body: str) -> ET.Element:
        """POST an XML payload to the AVR and return the parsed ElementTree root."""
        session = await self._get_session()
        url = f"{self.base_url}{path}"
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

    async def _http_get_text(self, path: str) -> str:
        """GET a URL on the AVR and return response text."""
        session = await self._get_session()
        url = f"{self.base_url}{path}"
        try:
            async with session.get(url, timeout=self.timeout) as resp:
                if resp.status >= 400:
                    raise DenonConnectionError(f"HTTP {resp.status} from {url}")
                return await resp.text()
        except DenonX3800HError:
            raise
        except Exception as err:
            raise DenonConnectionError(f"HTTP GET to {url} failed: {err}") from err

    async def _http_send_direct_command(self, command: str) -> None:
        """Send a Denon control command over HTTP GET fallback."""
        encoded = quote(command, safe="")
        await self._http_get_text(f"{URL_DIRECT_COMMAND}?{encoded}")

    async def async_fetch_device_info(self) -> DeviceMetadata:
        """Query AVR identity (friendly name, model, MAC, firmware) for setup & DeviceInfo."""
        # 1. Try AppCommand GetFriendlyName (fast and reliable on port 8080)
        try:
            root = await self._http_post_xml(
                URL_APP_COMMAND,
                '<?xml version="1.0" encoding="utf-8"?>'
                '<tx><cmd id="1">GetFriendlyName</cmd></tx>',
            )
            friendly = root.findtext(".//friendlyname")
            if friendly and friendly.strip():
                self.state.device.friendly_name = friendly.strip()
        except DenonX3800HError as err:
            _LOGGER.debug("GetFriendlyName failed: %s", err)

        # 2. Try Deviceinfo.xml for model name, MAC address, firmware version
        try:
            xml_text = await self._http_get_text(URL_DEVICE_INFO)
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

    async def async_poll_http(self) -> ReceiverState:
        """Poll HTTP AppCommand.xml & AppCommand0300.xml to reconcile full receiver state."""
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
        self._parse_app_command_response(root, sent_commands=sent_commands)

        # Fetch rich audio & video signal diagnostics via AppCommand0300.xml
        # (non-fatal if receiver is in standby or command returns empty)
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

    def _parse_app_command_response(
        self, root: ET.Element, *, sent_commands: list[str] | None = None
    ) -> None:
        """Parse an `<rx>` response from `/goform/AppCommand.xml`."""
        cmds = root.findall("./cmd")
        use_positional = sent_commands is not None and len(cmds) == len(sent_commands)

        for idx, cmd in enumerate(cmds):
            cmd_name = sent_commands[idx] if use_positional and sent_commands else None

            # Friendly Name
            friendly = cmd.findtext("friendlyname")
            if friendly and friendly.strip():
                self.state.device.friendly_name = friendly.strip()

            # Renamed input sources
            func_rename = cmd.find("functionrename")
            if func_rename is not None:
                self._parse_function_rename(func_rename)
            elif (cmd.findtext("ret") or "").strip() == "GetRenameSource":
                self._parse_function_rename(cmd)

            # Hidden / deleted input sources
            func_delete = cmd.find("functiondelete")
            if func_delete is not None:
                self._parse_function_delete(func_delete)
            elif (cmd.findtext("ret") or "").strip() == "GetDeletedSource":
                self._parse_function_delete(cmd)

            # Zone Power, Source, Volume, Mute
            for zone_idx in (1, 2, 3):
                z_el = cmd.find(f"zone{zone_idx}")
                if z_el is None:
                    continue
                zone = self.state.zones[zone_idx]

                # Explicit child tags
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

                # Direct text inside <zoneN> (no child elements), e.g.:
                #   GetAllZonePowerStatus -> <zone1>ON</zone1>
                #   GetAllZoneMuteStatus  -> <zone1>off</zone1>
                #   GetAllZoneSource      -> <zone1>SAT/CBL</zone1>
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

            # Surround / Sound Mode
            surround = cmd.findtext("surround")
            if surround and surround.strip():
                raw_mode = surround.strip()
                self.state.zones[1].sound_mode = SOUND_MODES.get(raw_mode.upper(), raw_mode)

            # Eco Mode
            eco = cmd.findtext("ecomode") or cmd.findtext("eco")
            if eco and eco.strip().upper() in ECO_MODE_MAP:
                self.state.video_device.eco_mode = ECO_MODE_MAP[eco.strip().upper()]

            # Dimmer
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

        _LOGGER.debug("Denon X3800H sources after GetRenameSource: %s", self.state.sources)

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
        _LOGGER.debug("Denon X3800H deleted/hidden sources: %s", deleted)

    def _parse_app_command_0300_response(self, root: ET.Element) -> None:
        """Parse `<rx>` response from `/goform/AppCommand0300.xml`."""
        for cmd in root.findall("./cmd"):
            name = (cmd.findtext("name") or "").strip()
            params: dict[str, str] = {}
            for param in cmd.findall(".//param"):
                pname = param.attrib.get("name", "").strip().lower()
                if pname:
                    params[pname] = (param.text or "").strip()

            if name == "GetAudioInfo" or any(k in params for k in ("format", "fs", "sigchannel", "inputmode")):
                if "inputmode" in params:
                    self.state.signal_info.audio_input_mode = _clean_signal_value(params["inputmode"])
                if "format" in params:
                    self.state.signal_info.audio_format = _clean_signal_value(params["format"])
                if "fs" in params:
                    self.state.signal_info.audio_sample_rate = _clean_signal_value(params["fs"])
                if "sigchannel" in params:
                    self.state.signal_info.audio_input_signal = _clean_signal_value(params["sigchannel"])

            if name == "GetVideoInfo" or any(k in params for k in ("inputres", "outputres", "colorspace", "hdr")):
                if "inputres" in params:
                    self.state.signal_info.video_input_resolution = _clean_signal_value(params["inputres"])
                if "outputres" in params:
                    self.state.signal_info.video_output_resolution = _clean_signal_value(params["outputres"])
                if "colorspace" in params:
                    self.state.signal_info.video_color_space = _clean_signal_value(params["colorspace"])
                if "hdr" in params:
                    self.state.signal_info.video_hdr = _clean_signal_value(params["hdr"])

    # ------------------------------------------------------------------
    # High-level AVR-X3800H control methods
    # ------------------------------------------------------------------

    async def async_set_zone_power(self, zone: int, on: bool) -> None:
        """Turn a zone (1, 2, or 3) on or off."""
        if zone == 1:
            await self.async_send_command("ZMON" if on else "ZMOFF")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}{'ON' if on else 'OFF'}")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")

    async def async_set_system_standby(self) -> None:
        """Put the entire receiver into standby."""
        await self.async_send_command("PWSTANDBY")

    async def async_set_zone_volume_raw(self, zone: int, raw_volume: float) -> None:
        """Set zone volume using raw Denon scale (0.0..98.0)."""
        if zone == 1:
            encoded = encode_denon_volume(raw_volume, allow_half_step=True)
            await self.async_send_command(f"MV{encoded}")
        elif zone in (2, 3):
            encoded = encode_denon_volume(raw_volume, allow_half_step=False)
            await self.async_send_command(f"Z{zone}{encoded}")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")

    async def async_set_zone_volume(self, zone: int, volume_level: float) -> None:
        """Set zone volume using normalized Home Assistant 0.0..1.0 scale."""
        if zone not in self.state.zones:
            raise DenonCommandError(f"Unsupported zone: {zone}")
        max_vol = self.state.zones[zone].max_volume_raw or DEFAULT_MAX_VOLUME
        clamped = max(0.0, min(1.0, volume_level))
        await self.async_set_zone_volume_raw(zone, clamped * max_vol)

    async def async_volume_up(self, zone: int) -> None:
        """Step zone volume up."""
        if zone == 1:
            await self.async_send_command("MVUP")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}UP")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")

    async def async_volume_down(self, zone: int) -> None:
        """Step zone volume down."""
        if zone == 1:
            await self.async_send_command("MVDOWN")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}DOWN")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")

    async def async_set_zone_mute(self, zone: int, muted: bool) -> None:
        """Mute or unmute a zone."""
        suffix = "ON" if muted else "OFF"
        if zone == 1:
            await self.async_send_command(f"MU{suffix}")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}MU{suffix}")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")

    async def async_select_source(self, zone: int, source_code: str) -> None:
        """Select input source by Denon protocol code (e.g. 'SAT/CBL', 'BD', 'TV')."""
        code = _normalize_source_code(source_code)
        if zone == 1:
            await self.async_send_command(f"SI{code}")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}{code}")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")

    async def async_select_sound_mode(self, mode_code: str) -> None:
        """Select Main Zone surround / sound mode."""
        await self.async_send_command(f"MS{mode_code.strip().upper()}")

    async def async_set_speaker_preset(self, option: str) -> None:
        """Switch between Speaker Preset 1 and Preset 2."""
        code = SPEAKER_PRESET_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid speaker preset: {option}")
        await self.async_send_command(f"SPPR {code}")

    async def async_set_audyssey_multeq(self, option: str) -> None:
        """Set Audyssey MultEQ XT32 curve."""
        code = AUDYSSEY_MULTEQ_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Audyssey MultEQ mode: {option}")
        await self.async_send_command(f"PSMULTEQ:{code}")

    async def async_set_dirac_filter(self, option: str) -> None:
        """Select Dirac Live filter slot (1-3) or OFF."""
        code = DIRAC_FILTER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dirac filter option: {option}")
        await self.async_send_command(f"PSDIRAC {code}")

    async def async_set_dynamic_eq(self, enabled: bool) -> None:
        """Enable or disable Audyssey Dynamic EQ."""
        await self.async_send_command(f"PSDYNEQ {'ON' if enabled else 'OFF'}")

    async def async_set_dynamic_volume(self, option: str) -> None:
        """Set Audyssey Dynamic Volume level."""
        code = DYNAMIC_VOLUME_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dynamic Volume option: {option}")
        await self.async_send_command(f"PSDYNVOL {code}")

    async def async_set_ref_level_offset(self, option: str) -> None:
        """Set Audyssey Reference Level Offset (0/5/10/15 dB)."""
        code = REF_LEVEL_OFFSET_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Reference Level Offset: {option}")
        await self.async_send_command(f"PSREFLEV {code}")

    async def async_set_cinema_eq(self, enabled: bool) -> None:
        """Enable or disable Cinema EQ."""
        await self.async_send_command(f"PSCINEMA EQ.{'ON' if enabled else 'OFF'}")

    async def async_set_dialogue_enhancer(self, option: str) -> None:
        """Set Dialogue Enhancer level."""
        code = DIALOGUE_ENHANCER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dialogue Enhancer option: {option}")
        await self.async_send_command(f"PSDEH {code}")

    async def async_set_dialog_level_adjust(self, enabled: bool) -> None:
        """Enable or disable Dialog Level Adjust."""
        await self.async_send_command(f"PSDIL {'ON' if enabled else 'OFF'}")

    async def async_set_dialog_level_db(self, db_value: float) -> None:
        """Set Dialog Level trim (-12.0..+12.0 dB)."""
        encoded = encode_denon_trim_db(db_value)
        await self.async_send_command(f"PSDIL {encoded}")

    async def async_set_audio_restorer(self, option: str) -> None:
        """Set Compressed Audio Restorer level."""
        code = RESTORER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Audio Restorer option: {option}")
        await self.async_send_command(f"PSRSTR {code}")

    async def async_set_subwoofer_level_adjust(self, enabled: bool) -> None:
        """Enable or disable global Subwoofer Level Adjust."""
        await self.async_send_command(f"PSSWL {'ON' if enabled else 'OFF'}")

    async def async_set_subwoofer_level_db(self, sub_index: int, db_value: float) -> None:
        """Set independent Subwoofer 1..4 channel trim (-12.0..+12.0 dB)."""
        chan = SUBWOOFER_CHANNELS.get(sub_index)
        if chan is None:
            raise DenonCommandError(f"Invalid subwoofer index: {sub_index} (must be 1..4)")
        encoded = encode_denon_trim_db(db_value)
        await self.async_send_command(f"CV{chan} {encoded}")

    async def async_set_hdmi_output(self, option: str) -> None:
        """Set HDMI Monitor Output (Auto / Monitor 1 / Monitor 2)."""
        code = HDMI_OUTPUT_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid HDMI output option: {option}")
        await self.async_send_command(f"VSMONI{code}")

    async def async_set_eco_mode(self, option: str) -> None:
        """Set Eco Mode (On / Auto / Off)."""
        code = ECO_MODE_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Eco Mode option: {option}")
        await self.async_send_command(f"ECO{code}")

    async def async_set_dimmer(self, option: str) -> None:
        """Set front panel display dimmer."""
        code = DIMMER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dimmer option: {option}")
        await self.async_send_command(f"DIM {code}")

    async def async_select_quick_select(self, zone: int, slot: int) -> None:
        """Trigger Quick Select 1..4 for Main Zone, Zone 2, or Zone 3."""
        if slot not in (1, 2, 3, 4):
            raise DenonCommandError(f"Quick Select slot must be 1..4, got {slot}")
        if zone == 1:
            await self.async_send_command(f"MSQUICK{slot}")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}QUICK{slot}")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")
