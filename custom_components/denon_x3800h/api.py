"""Pure async Telnet (TCP port 23) client for the Denon AVR/AVC-X3800H."""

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
    AUDYSSEY_MULTEQ_MAP,
    AUDYSSEY_MULTEQ_REVERSE,
    AUTO_STANDBY_MAP,
    AUTO_STANDBY_REVERSE,
    BT_TRANSMITTER_MAP,
    BT_TRANSMITTER_REVERSE,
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
    DISTANCE_MAX_M,
    DISTANCE_MIN_M,
    DYNAMIC_VOLUME_MAP,
    DYNAMIC_VOLUME_REVERSE,
    ECO_MODE_MAP,
    ECO_MODE_REVERSE,
    HDMI_AUDIO_OUT_MAP,
    HDMI_AUDIO_OUT_REVERSE,
    HDMI_OUTPUT_MAP,
    HDMI_OUTPUT_REVERSE,
    LPF_FOR_LFE_MAP,
    LPF_FOR_LFE_REVERSE,
    REF_LEVEL_OFFSET_MAP,
    REF_LEVEL_OFFSET_REVERSE,
    RESTORER_MAP,
    RESTORER_REVERSE,
    SOUND_MODES,
    SOURCE_CODE_ALIASES,
    SPEAKER_DISTANCE_INDEX_MAP,
    SPEAKER_DISTANCE_INDEX_REVERSE,
    SPEAKER_LEVEL_CV_MAP,
    SPEAKER_LEVEL_CV_REVERSE,
    SPEAKER_PRESET_MAP,
    SPEAKER_PRESET_REVERSE,
    SUBWOOFER_CHANNELS,
    SUBWOOFER_OUTPUT_MAP,
    SUBWOOFER_OUTPUT_REVERSE,
    SURROUND_LEVEL_COMPENSATION_MAP,
    SURROUND_LEVEL_COMPENSATION_REVERSE,
    TELNET_COMMAND_SPACING,
    TELNET_INIT_QUERIES,
    TELNET_RECONNECT_MAX_DELAY,
    TELNET_RECONNECT_MIN_DELAY,
    VIDEO_MODE_MAP,
    VIDEO_MODE_REVERSE,
    WEB_AUDIO_GET,
    WEB_AUDIO_SET,
    WEB_SPEAKERS_GET,
    WEB_SPEAKERS_SET,
)
from .state import (
    ReceiverState,
    decode_denon_tone_db,
    decode_denon_trim_db,
    decode_denon_volume,
    encode_denon_tone_db,
    encode_denon_trim_db,
    encode_denon_volume,
)

_LOGGER = logging.getLogger(__name__)

_RE_CV_SUB = re.compile(r"^CV(SW[2-4]?)\s+(.+)$")
_RE_CV_CHANNEL = re.compile(r"^CV([A-Z]{1,3})\s+(.+)$")
_RE_PSSWL_NUM = re.compile(r"^PSSWL([2-4]?)\s+(.+)$")
_RE_MV_VAL = re.compile(r"^MV(\d{2,3})$")
_RE_MVMAX = re.compile(r"^MVMAX\s+(\d{2,3})$")
_RE_ZONE_VOL = re.compile(r"^Z([23])(\d{2,3})$")
_RE_MAIN_SLP = re.compile(r"^SLP(OFF|\d{3})$")
_RE_ZONE_SLP = re.compile(r"^Z([23])SLP(OFF|\d{3})$")

StateCallback = Callable[[ReceiverState], None]


class DenonX3800HError(Exception):
    """Base exception for Denon AVR-X3800H errors."""


class DenonConnectionError(DenonX3800HError):
    """Raised when the receiver cannot be reached over Telnet."""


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
    """Normalize a Denon source identifier to its canonical Telnet source code."""
    cleaned = " ".join(raw.strip().split())
    upper = cleaned.upper()
    return SOURCE_CODE_ALIASES.get(upper, upper)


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
    """Pure Telnet (TCP port 23) push + command client for the Denon AVR/AVC-X3800H."""

    def __init__(
        self,
        host: str,
        *,
        telnet_port: int = DEFAULT_TELNET_PORT,
        web_port: int = DEFAULT_WEB_PORT,
        show_all_sources: bool = False,
        timeout: float = DEFAULT_TIMEOUT,
        command_spacing: float = TELNET_COMMAND_SPACING,
        session: Any | None = None,
    ) -> None:
        """Initialize the Telnet-primary Denon X3800H client."""
        self.host = host
        self.telnet_port = telnet_port
        self.web_port = web_port
        self.timeout = timeout
        self._command_spacing = command_spacing
        self._session = session
        self._owns_session = False

        self.state = ReceiverState(show_all_sources=show_all_sources)
        self._callbacks: list[StateCallback] = []

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._telnet_task: asyncio.Task[None] | None = None
        self._web_refresh_task: asyncio.Task[None] | None = None
        self._closing = False
        self._send_lock = asyncio.Lock()
        self._web_lock = asyncio.Lock()
        self._last_command_ts: float = 0.0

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

    async def async_probe(self) -> None:
        """Validate Telnet reachability by opening a short probe connection and querying PW?."""
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.telnet_port),
                timeout=self.timeout,
            )
        except (OSError, TimeoutError) as err:
            raise DenonConnectionError(
                f"Cannot connect to Telnet at {self.host}:{self.telnet_port}: {err}"
            ) from err

        try:
            writer.write(b"PW?\r")
            await asyncio.wait_for(writer.drain(), timeout=self.timeout)
            # Wait briefly for a Telnet response; even if silent in deep standby, TCP succeeded
            with contextlib.suppress(TimeoutError):
                chunk = await asyncio.wait_for(reader.read(256), timeout=1.5)
                if chunk:
                    for raw_line in chunk.split(b"\r"):
                        line = raw_line.decode("utf-8", errors="ignore").strip("\n\r ")
                        if line:
                            self.process_telnet_line(line)
        except OSError as err:
            raise DenonConnectionError(
                f"Telnet probe failed on {self.host}:{self.telnet_port}: {err}"
            ) from err
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def async_start(self) -> None:
        """Start the persistent Telnet listener."""
        self._closing = False
        if self._telnet_task is None or self._telnet_task.done():
            self._telnet_task = asyncio.create_task(
                self._telnet_loop(),
                name=f"denon_x3800h_telnet_{self.host}",
            )

    async def async_close(self) -> None:
        """Stop the Telnet listener and close the socket."""
        self._closing = True
        if self._web_refresh_task is not None:
            self._web_refresh_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._web_refresh_task
            self._web_refresh_task = None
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

                init_task = asyncio.create_task(self.async_refresh())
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

    async def async_refresh(self) -> None:
        """Issue all Telnet status queries and sync the 3 non-Telnet speaker/Audyssey settings."""
        for query in TELNET_INIT_QUERIES:
            if self._closing or not self.state.telnet_connected:
                return
            try:
                await self._write_telnet_line(query)
            except DenonX3800HError:
                return
        if not self._closing:
            await self.async_refresh_web_extras()

    async def _get_session(self) -> Any:
        """Return the aiohttp ClientSession (created lazily only when needed)."""
        if self._session is None:
            import aiohttp

            self._session = aiohttp.ClientSession()
            self._owns_session = True
        return self._session

    async def _web_request_text(self, path: str) -> str:
        """Issue a serialized HTTP GET to the X3800H port 11080 Web Control server."""
        session = await self._get_session()
        url = f"http://{self.host}:{self.web_port}{path}"
        async with self._web_lock:
            try:
                async with session.get(url, timeout=self.timeout) as resp:
                    if resp.status >= 400:
                        raise DenonConnectionError(f"HTTP {resp.status} from {url}")
                    return await resp.text()
            except DenonX3800HError:
                raise
            except Exception as err:
                raise DenonConnectionError(f"Web Control request to {url} failed: {err}") from err

    async def async_refresh_web_extras(self) -> None:
        """Fetch the 3 X3800H settings not exposed by Telnet (Subwoofer Output, LPF, SLC)."""
        if self._session is None:
            # Avoid creating an unmanaged aiohttp session in offline unit tests unless requested
            try:
                import aiohttp  # noqa: F401
            except ImportError:
                return

        changed = False
        # 1. Subwoofer Output (LFE / LFE+Main) - /ajax/speakers/get_config?type=16
        try:
            root = ET.fromstring(await self._web_request_text(f"{WEB_SPEAKERS_GET}?type=16"))
            val = (root.findtext("Value") or "").strip()
            if val in SUBWOOFER_OUTPUT_MAP:
                self.state.audio_eq.subwoofer_output = SUBWOOFER_OUTPUT_MAP[val]
                changed = True
        except (DenonX3800HError, ET.ParseError) as err:
            _LOGGER.debug("Subwoofer Output (type=16) refresh skipped: %s", err)

        # 2. Low Pass Filter for LFE - /ajax/speakers/get_config?type=17
        try:
            root = ET.fromstring(await self._web_request_text(f"{WEB_SPEAKERS_GET}?type=17"))
            val = (root.findtext("Value") or "").strip()
            if val in LPF_FOR_LFE_MAP:
                self.state.audio_eq.lpf_for_lfe = LPF_FOR_LFE_MAP[val]
                changed = True
        except (DenonX3800HError, ET.ParseError) as err:
            _LOGGER.debug("LPF for LFE (type=17) refresh skipped: %s", err)

        # 3. Surround Level Compensation - /ajax/audio/get_config?type=9
        try:
            root = ET.fromstring(await self._web_request_text(f"{WEB_AUDIO_GET}?type=9"))
            val = (root.findtext("SurroundLevelCompensation") or "").strip()
            if val in SURROUND_LEVEL_COMPENSATION_MAP:
                self.state.audio_eq.surround_level_compensation = SURROUND_LEVEL_COMPENSATION_MAP[
                    val
                ]
                changed = True
        except (DenonX3800HError, ET.ParseError) as err:
            _LOGGER.debug("Surround Level Compensation (audio type=9) refresh skipped: %s", err)

        # 4. Speaker Distances - /ajax/speakers/get_config?type=4
        try:
            root = ET.fromstring(await self._web_request_text(f"{WEB_SPEAKERS_GET}?type=4"))
            unit_code = (root.findtext("Unit") or "").strip()
            if unit_code == "1":
                self.state.audio_eq.distance_unit = "m"
            elif unit_code == "2":
                self.state.audio_eq.distance_unit = "ft"
            elif unit_code == "3":
                self.state.audio_eq.distance_unit = "ms"
            list_el = root.find("List")
            if list_el is not None:
                for spk in list_el.findall("Speaker"):
                    idx = (spk.attrib.get("index") or "").strip()
                    display = (spk.attrib.get("display") or "").strip()
                    raw_text = (spk.text or "").strip()
                    chan_key = SPEAKER_DISTANCE_INDEX_REVERSE.get(idx)
                    if chan_key is None or display not in ("2", "3") or not raw_text.isdigit():
                        continue
                    # Denon stores distances in centimeters (0..1800 -> 0.00..18.00 m)
                    meters = round(int(raw_text) / 100.0, 2)
                    self.state.audio_eq.channel_distances_m[chan_key] = max(
                        DISTANCE_MIN_M, min(DISTANCE_MAX_M, meters)
                    )
                    changed = True
        except (DenonX3800HError, ET.ParseError) as err:
            _LOGGER.debug("Speaker Distances (type=4) refresh skipped: %s", err)

        if changed:
            self._notify_callbacks()

    def _schedule_web_extras_refresh(self) -> None:
        """Schedule a non-overlapping Web Control extras refresh (e.g., on power-on)."""
        if self._closing:
            return
        if self._web_refresh_task is not None and not self._web_refresh_task.done():
            return
        self._web_refresh_task = asyncio.create_task(
            self.async_refresh_web_extras(),
            name=f"denon_x3800h_web_extras_{self.host}",
        )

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
                was_powered_on = self.state.system_power is True
                if self.process_telnet_line(line):
                    self._notify_callbacks()
                    if not was_powered_on and self.state.system_power is True:
                        self._schedule_web_extras_refresh()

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
        """Send a raw Denon Telnet command."""
        cleaned = command.strip()
        if not cleaned:
            raise DenonCommandError("Command cannot be empty")
        await self._write_telnet_line(cleaned)

    # ------------------------------------------------------------------
    # Pure Telnet event parser
    # ------------------------------------------------------------------

    def process_telnet_line(self, line: str) -> bool:
        """Parse a single Denon Telnet event line and mutate `self.state`."""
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

        # Main Zone Sound Mode (ignore MSQUICK* triggers)
        if msg.startswith("MS") and not msg.startswith("MSQUICK"):
            mode = msg[2:].strip()
            if mode and mode != "?":
                self.state.zones[1].sound_mode = SOUND_MODES.get(mode, mode)
                return True
            return False

        # Main Zone Sleep Timer (SLPOFF / SLP030)
        if m := _RE_MAIN_SLP.match(msg):
            val = m.group(1)
            self.state.zones[1].sleep_timer_min = 0 if val == "OFF" else int(val)
            return True

        # Zone 2 & Zone 3
        if msg.startswith(("Z2", "Z3")):
            return self._parse_secondary_zone(msg)

        # Custom Renamed Input Sources (SSFUN<CODE> <Custom Label>)
        if msg.startswith("SSFUN"):
            rest = msg[5:].strip()
            if not rest or rest == "END" or rest == "?":
                return False
            code_part, sep, label_part = rest.partition(" ")
            if code_part:
                code = _normalize_source_code(code_part)
                label = label_part.strip() if sep and label_part.strip() else code
                self.state.sources[code] = label
                return True
            return False

        # Deleted / Hidden Input Sources (SSSOD<CODE> USE|DEL)
        if msg.startswith("SSSOD"):
            rest = msg[5:].strip()
            if not rest or rest == "END" or rest == "?":
                return False
            code_part, sep, status = rest.rpartition(" ")
            if sep and code_part:
                code = _normalize_source_code(code_part)
                st = status.strip().upper()
                if st == "DEL":
                    self.state.deleted_sources.add(code)
                    return True
                if st == "USE":
                    self.state.deleted_sources.discard(code)
                    return True
            return False

        # Speaker Preset (SPPR 1 / SPPR 2)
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

        # Dirac Live Filter Slot (PSDIRAC 1/2/3/OFF)
        if msg.startswith("PSDIRAC "):
            val = msg[len("PSDIRAC ") :].strip().upper()
            if val in DIRAC_FILTER_MAP:
                self.state.audio_eq.dirac_filter = DIRAC_FILTER_MAP[val]
                return True
            return False

        # Audyssey Dynamic EQ / Dynamic Volume / Ref Level / LFC / Containment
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

        if msg.startswith("PSLFC "):
            parsed = _parse_on_off(msg[len("PSLFC ") :])
            if parsed is not None:
                self.state.audio_eq.audyssey_lfc = parsed
                return True
            return False

        if msg.startswith("PSCNTAMT "):
            val = msg[len("PSCNTAMT ") :].strip()
            if val.isdigit():
                num = int(val)
                if 1 <= num <= 7:
                    self.state.audio_eq.audyssey_lfc_containment = num
                    return True
            return False

        # Surround Parameters: Cinema EQ, Loudness Management, Speaker Virtualizer
        if msg.startswith("PSCINEMA EQ."):
            parsed = _parse_on_off(msg[len("PSCINEMA EQ.") :])
            if parsed is not None:
                self.state.audio_eq.cinema_eq = parsed
                return True
            return False

        if msg.startswith("PSLOM "):
            parsed = _parse_on_off(msg[len("PSLOM ") :])
            if parsed is not None:
                self.state.audio_eq.loudness_management = parsed
                return True
            return False

        if msg.startswith("PSSPV "):
            parsed = _parse_on_off(msg[len("PSSPV ") :])
            if parsed is not None:
                self.state.audio_eq.speaker_virtualizer = parsed
                return True
            return False

        # Tone Control, Bass, Treble
        if msg.startswith("PSTONE CTRL "):
            parsed = _parse_on_off(msg[len("PSTONE CTRL ") :])
            if parsed is not None:
                self.state.audio_eq.tone_control = parsed
                return True
            return False

        if msg.startswith("PSBAS "):
            val = decode_denon_tone_db(msg[len("PSBAS ") :])
            if val is not None:
                self.state.audio_eq.bass_db = val
                return True
            return False

        if msg.startswith("PSTRE "):
            val = decode_denon_tone_db(msg[len("PSTRE ") :])
            if val is not None:
                self.state.audio_eq.treble_db = val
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

        # Compressed Audio Restorer & Audio Delay
        if msg.startswith("PSRSTR "):
            val = msg[len("PSRSTR ") :].strip().upper()
            if val in RESTORER_MAP:
                self.state.audio_eq.audio_restorer = RESTORER_MAP[val]
                return True
            return False

        if msg.startswith("PSDELAY "):
            val = msg[len("PSDELAY ") :].strip()
            if val.isdigit():
                self.state.audio_eq.audio_delay_ms = int(val)
                return True
            return False

        # All Zone Stereo
        if msg.startswith("MNZST "):
            parsed = _parse_on_off(msg[len("MNZST ") :])
            if parsed is not None:
                self.state.audio_eq.all_zone_stereo = parsed
                return True
            return False

        # Subwoofer On/Off (PSSWR ON/OFF)
        if msg.startswith("PSSWR "):
            parsed = _parse_on_off(msg[len("PSSWR ") :])
            if parsed is not None:
                self.state.audio_eq.subwoofer = parsed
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

        # Channel Volume trims: Subwoofers 1..4 (CVSW..CVSW4) & Speaker channels (CVFL, CVC, CVSL, CVFDL, ...)
        if m := _RE_CV_SUB.match(msg):
            chan, val_str = m.group(1), m.group(2).strip()
            sub_idx = 1 if chan == "SW" else int(chan[-1])
            db_val = decode_denon_trim_db(val_str)
            if db_val is not None:
                self.state.audio_eq.subwoofer_levels_db[sub_idx] = db_val
                return True
            return False

        if m := _RE_CV_CHANNEL.match(msg):
            code, val_str = m.group(1), m.group(2).strip()
            chan_key = SPEAKER_LEVEL_CV_REVERSE.get(code)
            if chan_key is not None:
                db_val = decode_denon_trim_db(val_str)
                if db_val is not None:
                    self.state.audio_eq.channel_levels_db[chan_key] = db_val
                    if chan_key == "center":
                        self.state.audio_eq.center_level_db = db_val
                    return True
            return False

        # Video Monitor Out, Video Mode, HDMI Audio Out
        if msg.startswith("VSMONI"):
            val = msg[len("VSMONI") :].strip().upper()
            if val in HDMI_OUTPUT_MAP:
                self.state.video_device.hdmi_output = HDMI_OUTPUT_MAP[val]
                return True
            return False

        if msg.startswith("VSVPM"):
            val = msg[len("VSVPM") :].strip().upper()
            if val in VIDEO_MODE_MAP:
                self.state.video_device.video_mode = VIDEO_MODE_MAP[val]
                return True
            return False

        if msg.startswith("VSAUDIO "):
            val = msg[len("VSAUDIO ") :].strip().upper()
            if val in HDMI_AUDIO_OUT_MAP:
                self.state.video_device.hdmi_audio_out = HDMI_AUDIO_OUT_MAP[val]
                return True
            return False

        # Bluetooth Transmitter Mode (BTTX OFF / SP / BT)
        if msg.startswith("BTTX "):
            val = msg[len("BTTX ") :].strip().upper()
            if val in BT_TRANSMITTER_MAP:
                self.state.video_device.bt_transmitter_mode = BT_TRANSMITTER_MAP[val]
                return True
            return False

        # Eco Mode, Display Dimmer, Auto Standby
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

        if msg.startswith("STBY"):
            val = msg[len("STBY") :].strip().upper()
            if val in AUTO_STANDBY_MAP:
                self.state.video_device.auto_standby = AUTO_STANDBY_MAP[val]
                return True
            return False

        # Audio Signal Info Push Events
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

        if m := _RE_ZONE_SLP.match(msg):
            val = m.group(2)
            zone.sleep_timer_min = 0 if val == "OFF" else int(val)
            return True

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
    # High-level Pure Telnet control methods
    # ------------------------------------------------------------------

    async def async_set_zone_power(self, zone: int, on: bool) -> None:
        """Turn a zone (1, 2, or 3) on or off."""
        if zone == 1:
            await self.async_send_command("ZMON" if on else "ZMOFF")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}{'ON' if on else 'OFF'}")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")
        self.state.zones[zone].power = on
        if zone == 1:
            self.state.system_power = on
        self._notify_callbacks()

    async def async_set_system_standby(self) -> None:
        """Put the entire receiver into standby."""
        await self.async_send_command("PWSTANDBY")
        self.state.system_power = False
        self.state.zones[1].power = False
        self._notify_callbacks()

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
        self.state.zones[zone].volume_raw = max(0.0, min(DEFAULT_MAX_VOLUME, round(raw_volume * 2) / 2))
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
        self.state.zones[zone].muted = muted
        self._notify_callbacks()

    async def async_select_source(self, zone: int, source_code: str) -> None:
        """Select input source by Denon Telnet code (e.g. 'SAT/CBL', 'BD', 'TV')."""
        code = _normalize_source_code(source_code)
        if zone == 1:
            await self.async_send_command(f"SI{code}")
        elif zone in (2, 3):
            await self.async_send_command(f"Z{zone}{code}")
        else:
            raise DenonCommandError(f"Unsupported zone: {zone}")
        self.state.zones[zone].source_code = code
        self._notify_callbacks()

    async def async_select_sound_mode(self, mode_code: str) -> None:
        """Select Main Zone surround / sound mode."""
        code = mode_code.strip().upper()
        await self.async_send_command(f"MS{code}")
        self.state.zones[1].sound_mode = SOUND_MODES.get(code, code)
        self._notify_callbacks()

    async def async_set_sleep_timer(self, zone: int, minutes: int) -> None:
        """Set Sleep Timer (0..120 minutes, 0 = Off) for a zone."""
        if zone not in (1, 2, 3):
            raise DenonCommandError(f"Unsupported zone: {zone}")
        clamped = max(0, min(120, int(round(minutes))))
        prefix = "SLP" if zone == 1 else f"Z{zone}SLP"
        val = "OFF" if clamped == 0 else f"{clamped:03d}"
        await self.async_send_command(f"{prefix}{val}")
        self.state.zones[zone].sleep_timer_min = clamped
        self._notify_callbacks()

    async def async_set_speaker_preset(self, option: str) -> None:
        """Switch between Speaker Preset 1 and Preset 2."""
        code = SPEAKER_PRESET_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid speaker preset: {option}")
        await self.async_send_command(f"SPPR {code}")
        self.state.audio_eq.speaker_preset = option
        self._notify_callbacks()

    async def async_set_audyssey_multeq(self, option: str) -> None:
        """Set Audyssey MultEQ XT32 curve."""
        code = AUDYSSEY_MULTEQ_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Audyssey MultEQ mode: {option}")
        await self.async_send_command(f"PSMULTEQ:{code}")
        self.state.audio_eq.audyssey_multeq = option
        self._notify_callbacks()

    async def async_set_dirac_filter(self, option: str) -> None:
        """Select Dirac Live filter slot (1-3) or OFF."""
        code = DIRAC_FILTER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dirac filter option: {option}")
        await self.async_send_command(f"PSDIRAC {code}")
        self.state.audio_eq.dirac_filter = option
        self._notify_callbacks()

    async def async_set_dynamic_eq(self, enabled: bool) -> None:
        """Enable or disable Audyssey Dynamic EQ."""
        await self.async_send_command(f"PSDYNEQ {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.dynamic_eq = enabled
        self._notify_callbacks()

    async def async_set_dynamic_volume(self, option: str) -> None:
        """Set Audyssey Dynamic Volume level."""
        code = DYNAMIC_VOLUME_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dynamic Volume option: {option}")
        await self.async_send_command(f"PSDYNVOL {code}")
        self.state.audio_eq.dynamic_volume = option
        self._notify_callbacks()

    async def async_set_ref_level_offset(self, option: str) -> None:
        """Set Audyssey Reference Level Offset (0/5/10/15 dB)."""
        code = REF_LEVEL_OFFSET_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Reference Level Offset: {option}")
        await self.async_send_command(f"PSREFLEV {code}")
        self.state.audio_eq.ref_level_offset = option
        self._notify_callbacks()

    async def async_set_audyssey_lfc(self, enabled: bool) -> None:
        """Enable or disable Audyssey LFC."""
        await self.async_send_command(f"PSLFC {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.audyssey_lfc = enabled
        self._notify_callbacks()

    async def async_set_audyssey_lfc_containment(self, amount: int) -> None:
        """Set Audyssey LFC Containment Amount (1..7)."""
        clamped = max(1, min(7, int(round(amount))))
        await self.async_send_command(f"PSCNTAMT {clamped:02d}")
        self.state.audio_eq.audyssey_lfc_containment = clamped
        self._notify_callbacks()

    async def async_set_cinema_eq(self, enabled: bool) -> None:
        """Enable or disable Cinema EQ."""
        await self.async_send_command(f"PSCINEMA EQ.{'ON' if enabled else 'OFF'}")
        self.state.audio_eq.cinema_eq = enabled
        self._notify_callbacks()

    async def async_set_loudness_management(self, enabled: bool) -> None:
        """Enable or disable Loudness Management."""
        await self.async_send_command(f"PSLOM {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.loudness_management = enabled
        self._notify_callbacks()

    async def async_set_speaker_virtualizer(self, enabled: bool) -> None:
        """Enable or disable Speaker Virtualizer."""
        await self.async_send_command(f"PSSPV {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.speaker_virtualizer = enabled
        self._notify_callbacks()

    async def async_set_tone_control(self, enabled: bool) -> None:
        """Enable or disable Tone Control."""
        await self.async_send_command(f"PSTONE CTRL {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.tone_control = enabled
        self._notify_callbacks()

    async def async_set_bass_db(self, db_value: float) -> None:
        """Set Bass (-6..+6 dB)."""
        encoded = encode_denon_tone_db(db_value)
        await self.async_send_command(f"PSBAS {encoded}")
        self.state.audio_eq.bass_db = float(max(-6, min(6, int(round(db_value)))))
        self._notify_callbacks()

    async def async_set_treble_db(self, db_value: float) -> None:
        """Set Treble (-6..+6 dB)."""
        encoded = encode_denon_tone_db(db_value)
        await self.async_send_command(f"PSTRE {encoded}")
        self.state.audio_eq.treble_db = float(max(-6, min(6, int(round(db_value)))))
        self._notify_callbacks()

    async def async_set_dialogue_enhancer(self, option: str) -> None:
        """Set Dialogue Enhancer level."""
        code = DIALOGUE_ENHANCER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dialogue Enhancer option: {option}")
        await self.async_send_command(f"PSDEH {code}")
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
        self.state.audio_eq.dialog_level_db = max(-12.0, min(12.0, round(db_value * 2) / 2))
        self._notify_callbacks()

    async def async_set_audio_restorer(self, option: str) -> None:
        """Set Compressed Audio Restorer level."""
        code = RESTORER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Audio Restorer option: {option}")
        await self.async_send_command(f"PSRSTR {code}")
        self.state.audio_eq.audio_restorer = option
        self._notify_callbacks()

    async def async_set_audio_delay_ms(self, delay_ms: int) -> None:
        """Set Audio Delay (0..500 ms)."""
        clamped = max(0, min(500, int(round(delay_ms))))
        await self.async_send_command(f"PSDELAY {clamped:03d}")
        self.state.audio_eq.audio_delay_ms = clamped
        self._notify_callbacks()

    async def async_set_all_zone_stereo(self, enabled: bool) -> None:
        """Enable or disable All Zone Stereo."""
        await self.async_send_command(f"MNZST {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.all_zone_stereo = enabled
        self._notify_callbacks()

    async def async_set_subwoofer(self, enabled: bool) -> None:
        """Enable or disable Subwoofer output (PSSWR ON/OFF)."""
        await self.async_send_command(f"PSSWR {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.subwoofer = enabled
        self._notify_callbacks()

    async def async_set_subwoofer_level_adjust(self, enabled: bool) -> None:
        """Enable or disable global Subwoofer Level Adjust."""
        await self.async_send_command(f"PSSWL {'ON' if enabled else 'OFF'}")
        self.state.audio_eq.subwoofer_level_adjust = enabled
        self._notify_callbacks()

    async def async_set_subwoofer_level_db(self, sub_index: int, db_value: float) -> None:
        """Set independent Subwoofer 1..4 channel trim (-12.0..+12.0 dB)."""
        chan = SUBWOOFER_CHANNELS.get(sub_index)
        if chan is None:
            raise DenonCommandError(f"Invalid subwoofer index: {sub_index} (must be 1..4)")
        encoded = encode_denon_trim_db(db_value)
        await self.async_send_command(f"CV{chan} {encoded}")
        self.state.audio_eq.subwoofer_levels_db[sub_index] = max(
            -12.0, min(12.0, round(db_value * 2) / 2)
        )
        self._notify_callbacks()

    async def async_set_channel_level_db(self, channel_key: str, db_value: float) -> None:
        """Set any speaker channel trim (-12.0..+12.0 dB) via Telnet CV<code>."""
        code = SPEAKER_LEVEL_CV_MAP.get(channel_key)
        if code is None:
            raise DenonCommandError(f"Invalid speaker channel: {channel_key}")
        encoded = encode_denon_trim_db(db_value)
        await self.async_send_command(f"CV{code} {encoded}")
        clamped = max(-12.0, min(12.0, round(db_value * 2) / 2))
        self.state.audio_eq.channel_levels_db[channel_key] = clamped
        if channel_key == "center":
            self.state.audio_eq.center_level_db = clamped
        self._notify_callbacks()

    async def async_set_center_level_db(self, db_value: float) -> None:
        """Set Center channel trim (-12.0..+12.0 dB)."""
        await self.async_set_channel_level_db("center", db_value)

    async def async_set_channel_distance_m(self, channel_key: str, meters: float) -> None:
        """Set speaker distance (0.00..18.00 m) via Web Control /ajax/speakers/set_config?type=4."""
        idx = SPEAKER_DISTANCE_INDEX_MAP.get(channel_key)
        if idx is None:
            raise DenonCommandError(f"Invalid speaker distance channel: {channel_key}")
        clamped = max(DISTANCE_MIN_M, min(DISTANCE_MAX_M, round(float(meters), 2)))
        cm = int(round(clamped * 100))
        data = quote(
            f'<Distances><List><Speaker index="{idx}">{cm}</Speaker></List></Distances>',
            safe="",
        )
        await self._web_request_text(f"{WEB_SPEAKERS_SET}?type=4&data={data}")
        self.state.audio_eq.channel_distances_m[channel_key] = clamped
        self._notify_callbacks()

    async def async_reset_channel_levels(self) -> None:
        """Reset all channel volume trims to default."""
        await self.async_send_command("CVZRL")

    async def async_set_hdmi_output(self, option: str) -> None:
        """Set HDMI Monitor Output (Auto / Monitor 1 / Monitor 2)."""
        code = HDMI_OUTPUT_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid HDMI output option: {option}")
        await self.async_send_command(f"VSMONI{code}")
        self.state.video_device.hdmi_output = option
        self._notify_callbacks()

    async def async_set_video_mode(self, option: str) -> None:
        """Set HDMI Video Processing Mode (Auto / Game / Movie / Bypass)."""
        code = VIDEO_MODE_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Video Mode: {option}")
        await self.async_send_command(f"VSVPM{code}")
        self.state.video_device.video_mode = option
        self._notify_callbacks()

    async def async_set_hdmi_audio_out(self, option: str) -> None:
        """Set HDMI Audio Output (AVR / TV)."""
        code = HDMI_AUDIO_OUT_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid HDMI Audio Out option: {option}")
        await self.async_send_command(f"VSAUDIO {code}")
        self.state.video_device.hdmi_audio_out = option
        self._notify_callbacks()

    async def async_set_bt_transmitter_mode(self, option: str) -> None:
        """Set Bluetooth Transmitter mode (Off / Bluetooth+Speakers / Bluetooth Only)."""
        code = BT_TRANSMITTER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Bluetooth Transmitter mode: {option}")
        await self.async_send_command(f"BTTX {code}")
        self.state.video_device.bt_transmitter_mode = option
        self._notify_callbacks()

    async def async_set_eco_mode(self, option: str) -> None:
        """Set Eco Mode (On / Auto / Off)."""
        code = ECO_MODE_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Eco Mode option: {option}")
        await self.async_send_command(f"ECO{code}")
        self.state.video_device.eco_mode = option
        self._notify_callbacks()

    async def async_set_dimmer(self, option: str) -> None:
        """Set front panel display dimmer."""
        code = DIMMER_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Dimmer option: {option}")
        await self.async_send_command(f"DIM {code}")
        self.state.video_device.dimmer = option
        self._notify_callbacks()

    async def async_set_auto_standby(self, option: str) -> None:
        """Set Main Zone Auto Standby timer (15m / 30m / 60m / Off)."""
        code = AUTO_STANDBY_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Auto Standby option: {option}")
        await self.async_send_command(f"STBY{code}")
        self.state.video_device.auto_standby = option
        self._notify_callbacks()

    async def async_set_subwoofer_output(self, option: str) -> None:
        """Set Subwoofer Output mode (LFE / LFE + Main) via targeted Web Control endpoint."""
        code = SUBWOOFER_OUTPUT_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Subwoofer Output option: {option}")
        data = quote(f"<SubwooferOutput>{code}</SubwooferOutput>", safe="")
        await self._web_request_text(f"{WEB_SPEAKERS_SET}?type=16&data={data}")
        self.state.audio_eq.subwoofer_output = option
        self._notify_callbacks()

    async def async_set_lpf_for_lfe(self, option: str) -> None:
        """Set Low Pass Filter crossover for LFE (80..250 Hz) via targeted Web Control endpoint."""
        code = LPF_FOR_LFE_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid LPF for LFE option: {option}")
        data = quote(f"<LPFforLFE>{code}</LPFforLFE>", safe="")
        await self._web_request_text(f"{WEB_SPEAKERS_SET}?type=17&data={data}")
        self.state.audio_eq.lpf_for_lfe = option
        self._notify_callbacks()

    async def async_set_surround_level_compensation(self, option: str) -> None:
        """Set Audyssey Surround Level Compensation via targeted Web Control endpoint."""
        code = SURROUND_LEVEL_COMPENSATION_REVERSE.get(option)
        if code is None:
            raise DenonCommandError(f"Invalid Surround Level Compensation option: {option}")
        data = quote(f"<SurroundLevelCompensation>{code}</SurroundLevelCompensation>", safe="")
        await self._web_request_text(f"{WEB_AUDIO_SET}?type=9&data={data}")
        self.state.audio_eq.surround_level_compensation = option
        self._notify_callbacks()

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
