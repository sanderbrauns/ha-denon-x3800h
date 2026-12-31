"""Test fixtures, mock Denon AVR servers, and lightweight HA test shims."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import IntFlag, StrEnum
import sys
import types
from typing import Any, Generic, TypeVar
from urllib.parse import urlparse


def _install_ha_stubs_if_needed() -> None:
    """Install minimal Home Assistant + voluptuous stubs when HA is not installed.

    Allows running full unit tests in environments without Home Assistant Core installed.
    """
    if "voluptuous" not in sys.modules:
        try:
            __import__("voluptuous")
        except ImportError:
            vol = types.ModuleType("voluptuous")

            class _Marker:
                def __init__(self, key: str, default: Any = None) -> None:
                    self.schema = key
                    self.default = default

            vol.Required = lambda key, default=None: _Marker(key, default)
            vol.Optional = lambda key, default=None: _Marker(key, default)
            vol.Schema = lambda schema, **kw: schema
            vol.All = lambda *args: args
            vol.Coerce = lambda typ: typ
            vol.Range = lambda **kw: kw
            sys.modules["voluptuous"] = vol

    try:
        __import__("homeassistant")
        return
    except ImportError:
        pass

    T = TypeVar("T")

    def _make_mod(name: str) -> types.ModuleType:
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        if "." in name:
            parent_name, attr = name.rsplit(".", 1)
            parent = sys.modules.get(parent_name) or _make_mod(parent_name)
            setattr(parent, attr, mod)
        return mod

    _make_mod("homeassistant")

    # homeassistant.const
    ha_const = _make_mod("homeassistant.const")
    ha_const.CONF_HOST = "host"

    class EntityCategory(StrEnum):
        CONFIG = "config"
        DIAGNOSTIC = "diagnostic"

    ha_const.EntityCategory = EntityCategory

    # homeassistant.core
    ha_core = _make_mod("homeassistant.core")

    class HomeAssistant:
        def __init__(self) -> None:
            self.data: dict[str, Any] = {}
            self._static_paths: list[Any] = []
            self._extra_js_urls: list[str] = []
            self.http = types.SimpleNamespace(
                async_register_static_paths=self._async_register_static_paths
            )
            self.services = types.SimpleNamespace(
                _registered={},
                has_service=lambda d, s: (d, s) in self.services._registered,
                async_register=lambda d, s, h, schema=None: self.services._registered.__setitem__(
                    (d, s), h
                ),
                async_remove=lambda d, s: self.services._registered.pop((d, s), None),
            )
            self.config_entries = types.SimpleNamespace(
                _entries=[],
                async_entries=lambda d: list(self.config_entries._entries),
                async_forward_entry_setups=self._async_noop,
                async_unload_platforms=self._async_true,
                async_reload=self._async_true,
            )

        async def _async_register_static_paths(self, configs: list[Any]) -> None:
            self._static_paths.extend(configs)

        async def _async_noop(self, *args: Any, **kwargs: Any) -> None:
            return None

        async def _async_true(self, *args: Any, **kwargs: Any) -> bool:
            return True

    class ServiceCall:
        def __init__(self, data: dict[str, Any]) -> None:
            self.data = data

    ha_core.HomeAssistant = HomeAssistant
    ha_core.ServiceCall = ServiceCall
    ha_core.callback = lambda fn: fn

    # homeassistant.exceptions
    ha_exc = _make_mod("homeassistant.exceptions")

    class HomeAssistantError(Exception):
        pass

    ha_exc.HomeAssistantError = HomeAssistantError

    # homeassistant.config_entries
    ha_ce = _make_mod("homeassistant.config_entries")

    class ConfigEntry(Generic[T]):
        def __init__(
            self,
            *,
            entry_id: str = "entry_1",
            unique_id: str | None = "aabbccddeeff",
            title: str = "Denon AVR-X3800H",
            data: dict[str, Any] | None = None,
            options: dict[str, Any] | None = None,
        ) -> None:
            self.entry_id = entry_id
            self.unique_id = unique_id
            self.title = title
            self.data = data or {}
            self.options = options or {}
            self.runtime_data: Any = None
            self._unloads: list[Callable[[], Any]] = []

        def async_on_unload(self, cb: Callable[[], Any]) -> None:
            self._unloads.append(cb)

        def add_update_listener(self, cb: Callable[..., Any]) -> Callable[[], None]:
            return lambda: None

    class ConfigFlow:
        def __init_subclass__(cls, domain: str | None = None, **kwargs: Any) -> None:
            super().__init_subclass__(**kwargs)
            cls.domain = domain

        def __init__(self) -> None:
            self.hass: Any = None
            self._unique_id: str | None = None

        async def async_set_unique_id(self, unique_id: str) -> None:
            self._unique_id = unique_id

        def _abort_if_unique_id_configured(self) -> None:
            return None

        def _abort_if_unique_id_mismatch(self) -> None:
            return None

        def async_create_entry(
            self, *, title: str, data: dict[str, Any], options: dict[str, Any] | None = None
        ) -> dict[str, Any]:
            return {"type": "create_entry", "title": title, "data": data, "options": options or {}}

        def async_show_form(
            self, *, step_id: str, data_schema: Any, errors: dict[str, str] | None = None
        ) -> dict[str, Any]:
            return {"type": "form", "step_id": step_id, "errors": errors or {}}

    class OptionsFlow:
        def async_create_entry(self, *, title: str, data: dict[str, Any]) -> dict[str, Any]:
            return {"type": "create_entry", "title": title, "data": data}

        def async_show_form(self, *, step_id: str, data_schema: Any) -> dict[str, Any]:
            return {"type": "form", "step_id": step_id}

    ha_ce.ConfigEntry = ConfigEntry
    ha_ce.ConfigFlow = ConfigFlow
    ha_ce.ConfigFlowResult = dict[str, Any]
    ha_ce.OptionsFlow = OptionsFlow

    # homeassistant.helpers.*
    _make_mod("homeassistant.helpers")

    ha_cv = _make_mod("homeassistant.helpers.config_validation")
    ha_cv.string = str

    ha_dr = _make_mod("homeassistant.helpers.device_registry")
    ha_dr.CONNECTION_NETWORK_MAC = "mac"

    @dataclass
    class DeviceInfo:
        identifiers: set[tuple[str, str]] = field(default_factory=set)
        connections: set[tuple[str, str]] = field(default_factory=set)
        manufacturer: str | None = None
        model: str | None = None
        name: str | None = None
        sw_version: str | None = None
        configuration_url: str | None = None

    ha_dr.DeviceInfo = DeviceInfo
    ha_dr.async_get = lambda hass: types.SimpleNamespace(async_get=lambda _id: None)

    ha_aiohttp = _make_mod("homeassistant.helpers.aiohttp_client")
    ha_aiohttp.async_get_clientsession = lambda hass, verify_ssl=True: None

    ha_ep = _make_mod("homeassistant.helpers.entity_platform")
    ha_ep.AddEntitiesCallback = Callable[[list[Any]], None]

    ha_uc = _make_mod("homeassistant.helpers.update_coordinator")

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator(Generic[T]):
        def __init__(
            self, hass: Any, logger: Any, *, name: str, update_interval: Any = None
        ) -> None:
            self.hass = hass
            self.logger = logger
            self.name = name
            self.update_interval = update_interval
            self.data: T | None = None
            self.last_update_success = True
            self._listeners: list[Callable[[], None]] = []

        def async_set_updated_data(self, data: T) -> None:
            self.data = data
            self.last_update_success = True
            for cb in list(self._listeners):
                cb()

        async def async_config_entry_first_refresh(self) -> None:
            self.data = await self._async_update_data()

        async def async_request_refresh(self) -> None:
            self.data = await self._async_update_data()

        async def _async_update_data(self) -> T:  # pragma: no cover
            raise NotImplementedError

    class CoordinatorEntity(Generic[T]):
        def __init__(self, coordinator: T) -> None:
            self.coordinator = coordinator

        async def async_added_to_hass(self) -> None:
            return None

        @property
        def available(self) -> bool:
            return bool(getattr(self.coordinator, "last_update_success", True))

    ha_uc.DataUpdateCoordinator = DataUpdateCoordinator
    ha_uc.CoordinatorEntity = CoordinatorEntity
    ha_uc.UpdateFailed = UpdateFailed

    ha_rs = _make_mod("homeassistant.helpers.restore_state")

    class RestoreEntity:
        _mock_last_state: Any = None

        async def async_added_to_hass(self) -> None:
            return None

        async def async_get_last_state(self) -> Any:
            return self._mock_last_state

    ha_rs.RestoreEntity = RestoreEntity

    # Entity descriptions & platforms
    _make_mod("homeassistant.components")

    # media_player
    ha_mp = _make_mod("homeassistant.components.media_player")

    class MediaPlayerDeviceClass(StrEnum):
        RECEIVER = "receiver"

    class MediaPlayerState(StrEnum):
        ON = "on"
        OFF = "off"

    class MediaPlayerEntityFeature(IntFlag):
        TURN_ON = 1
        TURN_OFF = 2
        VOLUME_SET = 4
        VOLUME_STEP = 8
        VOLUME_MUTE = 16
        SELECT_SOURCE = 32
        SELECT_SOUND_MODE = 64

    class MediaPlayerEntity:
        pass

    ha_mp.MediaPlayerDeviceClass = MediaPlayerDeviceClass
    ha_mp.MediaPlayerEntity = MediaPlayerEntity
    ha_mp.MediaPlayerEntityFeature = MediaPlayerEntityFeature
    ha_mp.MediaPlayerState = MediaPlayerState

    # select
    ha_sel = _make_mod("homeassistant.components.select")

    @dataclass(frozen=True, kw_only=True)
    class SelectEntityDescription:
        key: str
        translation_key: str | None = None
        icon: str | None = None
        entity_category: Any = None
        options: list[str] | None = None

    class SelectEntity:
        pass

    ha_sel.SelectEntity = SelectEntity
    ha_sel.SelectEntityDescription = SelectEntityDescription

    # switch
    ha_sw = _make_mod("homeassistant.components.switch")

    @dataclass(frozen=True, kw_only=True)
    class SwitchEntityDescription:
        key: str
        translation_key: str | None = None
        icon: str | None = None
        entity_category: Any = None

    class SwitchEntity:
        pass

    ha_sw.SwitchEntity = SwitchEntity
    ha_sw.SwitchEntityDescription = SwitchEntityDescription

    # number
    ha_num = _make_mod("homeassistant.components.number")

    class NumberMode(StrEnum):
        AUTO = "auto"
        BOX = "box"
        SLIDER = "slider"

    @dataclass(frozen=True, kw_only=True)
    class NumberEntityDescription:
        key: str
        translation_key: str | None = None
        icon: str | None = None
        entity_category: Any = None
        entity_registry_enabled_default: bool = True
        native_min_value: float | None = None
        native_max_value: float | None = None
        native_step: float | None = None
        native_unit_of_measurement: str | None = None
        mode: NumberMode = NumberMode.AUTO

    class NumberEntity:
        pass

    ha_num.NumberEntity = NumberEntity
    ha_num.NumberEntityDescription = NumberEntityDescription
    ha_num.NumberMode = NumberMode

    # button
    ha_btn = _make_mod("homeassistant.components.button")

    @dataclass(frozen=True, kw_only=True)
    class ButtonEntityDescription:
        key: str
        translation_key: str | None = None
        icon: str | None = None
        entity_category: Any = None

    class ButtonEntity:
        pass

    ha_btn.ButtonEntity = ButtonEntity
    ha_btn.ButtonEntityDescription = ButtonEntityDescription

    # sensor
    ha_sen = _make_mod("homeassistant.components.sensor")

    class SensorDeviceClass(StrEnum):
        ENUM = "enum"

    @dataclass(frozen=True, kw_only=True)
    class SensorEntityDescription:
        key: str
        translation_key: str | None = None
        icon: str | None = None
        entity_category: Any = None
        device_class: Any = None
        options: list[str] | None = None

    class SensorEntity:
        pass

    ha_sen.SensorDeviceClass = SensorDeviceClass
    ha_sen.SensorEntity = SensorEntity
    ha_sen.SensorEntityDescription = SensorEntityDescription

    # http & frontend (for bundled Lovelace card registration)
    ha_http = _make_mod("homeassistant.components.http")

    @dataclass
    class StaticPathConfig:
        url_path: str
        path: str
        cache_headers: bool = True

    ha_http.StaticPathConfig = StaticPathConfig

    ha_fe = _make_mod("homeassistant.components.frontend")

    def add_extra_js_url(hass: Any, url: str, es5: bool = False) -> None:
        hass._extra_js_urls.append(url)

    ha_fe.add_extra_js_url = add_extra_js_url


_install_ha_stubs_if_needed()


class MockHTTPResponse:
    """Async context manager mimicking aiohttp.ClientResponse."""

    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self._body = body

    async def text(self) -> str:
        return self._body

    async def __aenter__(self) -> MockHTTPResponse:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


class MockHTTPSession:
    """Mock aiohttp ClientSession recording POST/GET requests."""

    def __init__(self) -> None:
        self.post_routes: dict[str, tuple[int, str]] = {}
        self.get_routes: dict[str, tuple[int, str]] = {}
        self.requests: list[tuple[str, str, str | None]] = []

    def post(
        self, url: str, *, data: bytes | None = None, headers: Any = None, timeout: Any = None
    ) -> MockHTTPResponse:
        parsed = urlparse(url)
        body_str = data.decode("utf-8") if isinstance(data, bytes) else data
        self.requests.append(("POST", parsed.path, body_str))
        status, resp_body = self.post_routes.get(parsed.path, (404, ""))
        return MockHTTPResponse(status, resp_body)

    def get(self, url: str, *, timeout: Any = None) -> MockHTTPResponse:
        parsed = urlparse(url)
        full_path = f"{parsed.path}?{parsed.query}" if parsed.query else parsed.path
        self.requests.append(("GET", full_path, None))
        if full_path in self.get_routes:
            status, resp_body = self.get_routes[full_path]
        else:
            status, resp_body = self.get_routes.get(parsed.path, (200, "OK"))
        return MockHTTPResponse(status, resp_body)

    async def close(self) -> None:
        return None


class MockDenonTelnetServer:
    """Real loopback TCP server mimicking a Denon AVR-X3800H Telnet port."""

    def __init__(self, responses: dict[str, list[str]] | None = None) -> None:
        self.responses = responses or {}
        self.received_commands: list[str] = []
        self._server: asyncio.AbstractServer | None = None
        self._writers: list[asyncio.StreamWriter] = []
        self.port: int = 0

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle_client, "127.0.0.1", 0)
        sock = self._server.sockets[0]
        self.port = sock.getsockname()[1]

    async def stop(self) -> None:
        for w in list(self._writers):
            w.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def push(self, *lines: str) -> None:
        """Push unsolicited Denon Telnet events to all connected clients."""
        payload = "".join(f"{line}\r" for line in lines).encode("ascii")
        for w in list(self._writers):
            if not w.is_closing():
                w.write(payload)
                await w.drain()

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self._writers.append(writer)
        buf = bytearray()
        try:
            while True:
                chunk = await reader.read(1024)
                if not chunk:
                    break
                buf.extend(chunk)
                while b"\r" in buf:
                    raw, _, rest = buf.partition(b"\r")
                    buf = bytearray(rest)
                    cmd = raw.decode("ascii", errors="ignore").strip()
                    if not cmd:
                        continue
                    self.received_commands.append(cmd)
                    for reply in self.responses.get(cmd, []):
                        writer.write(f"{reply}\r".encode("ascii"))
                    await writer.drain()
        finally:
            if writer in self._writers:
                self._writers.remove(writer)
            writer.close()
