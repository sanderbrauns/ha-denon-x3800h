"""Tests for HA coordinator, pure-Telnet entity platforms, config flow, and translations."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, ServiceCall

from custom_components.denon_x3800h import async_setup_entry, async_unload_entry
from custom_components.denon_x3800h.api import DenonX3800HClient
from custom_components.denon_x3800h.button import DenonX3800HButton, async_setup_entry as setup_button
from custom_components.denon_x3800h.config_flow import DenonX3800HConfigFlow
from custom_components.denon_x3800h.const import (
    CONF_TELNET_PORT,
    CONF_ZONE2,
    CONF_ZONE3,
    DOMAIN,
    SERVICE_SELECT_QUICK_SELECT,
    SERVICE_SEND_COMMAND,
)
from custom_components.denon_x3800h.coordinator import DenonX3800HCoordinator
from custom_components.denon_x3800h.media_player import (
    DenonX3800HMediaPlayer,
    async_setup_entry as setup_media_player,
)
from custom_components.denon_x3800h.number import DenonX3800HNumber, async_setup_entry as setup_number
from custom_components.denon_x3800h.select import async_setup_entry as setup_select
from custom_components.denon_x3800h.sensor import DenonX3800HSensor, async_setup_entry as setup_sensor
from custom_components.denon_x3800h.switch import DenonX3800HSwitch, async_setup_entry as setup_switch
from tests.conftest import MockDenonTelnetServer

COMPONENT_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "denon_x3800h"
ROOT_DIR = Path(__file__).resolve().parents[1]


def test_manifest_hacs_and_translations_consistency() -> None:
    manifest = json.loads((COMPONENT_DIR / "manifest.json").read_text(encoding="utf-8"))
    hacs = json.loads((ROOT_DIR / "hacs.json").read_text(encoding="utf-8"))
    strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads((COMPONENT_DIR / "translations" / "en.json").read_text(encoding="utf-8"))

    assert manifest["domain"] == "denon_x3800h"
    assert manifest["config_flow"] is True
    assert manifest["iot_class"] == "local_push"
    assert manifest["requirements"] == []
    assert manifest["version"] == "3.4.0"
    assert hacs["name"] == "Denon AVR-X3800H"
    assert strings == en


def test_all_platforms_and_translation_keys() -> None:
    async def _run() -> None:
        server = MockDenonTelnetServer(
            responses={
                "PW?": ["PWON"],
                "ZM?": ["ZMON"],
                "MV?": ["MV455", "MVMAX 85"],
                "MU?": ["MUOFF"],
                "SI?": ["SISAT/CBL"],
                "MS?": ["MSDOLBY DIGITAL"],
                "Z2?": ["Z2OFF", "Z2NET", "Z235"],
                "Z2MU?": ["Z2MUON"],
                "SSFUN ?": ["SSFUNSAT/CBL Living Room TV", "SSFUNGAME PS5", "SSFUNEND"],
                "SSSOD ?": ["SSSODDVD DEL", "SSSODSAT/CBL USE", "SSSODEND"],
                "SPPR ?": ["SPPR 1"],
                "PSDIRAC ?": ["PSDIRAC 2"],
                "PSMULTEQ: ?": ["PSMULTEQ:AUDYSSEY"],
                "PSDYNEQ ?": ["PSDYNEQ ON"],
                "PSSWR ?": ["PSSWR ON"],
                "CV?": ["CVC 51", "CVSW 50", "CVSW2 515", "CVSW3 49", "CVSW4 475", "CVEND"],
                "VSMONI ?": ["VSMONI1"],
                "SSINFAISFOR ?": ["SSINFAISFOR Dolby Atmos"],
                "SSINFAISFSV ?": ["SSINFAISFSV 48 kHz"],
                "SSINFAISSIG ?": ["SSINFAISSIG 3/4/.1"],
            }
        )
        await server.start()
        try:
            hass = HomeAssistant()
            client = DenonX3800HClient("127.0.0.1", telnet_port=server.port, command_spacing=0.0)
            coordinator = DenonX3800HCoordinator(
                hass,
                client,
                entry_id="entry_1",
                unique_id="127_0_0_1_23",
                zone2_enabled=True,
                zone3_enabled=True,
            )
            await coordinator.async_start()

            for _ in range(50):
                if (
                    client.telnet_connected
                    and client.state.signal_info.audio_input_signal == "3/4/.1"
                    and client.state.sources.get("SAT/CBL") == "Living Room TV"
                ):
                    break
                await asyncio.sleep(0.02)

            entry = type("FakeEntry", (), {"runtime_data": coordinator})()
            strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
            entity_strings = strings["entity"]

            # Media players
            mps: list[DenonX3800HMediaPlayer] = []
            await setup_media_player(hass, entry, mps.extend)
            assert len(mps) == 3
            main_mp = mps[0]
            assert main_mp.available is True
            assert main_mp.state == "on"
            assert main_mp.source == "Living Room TV"
            assert main_mp.sound_mode == "Dolby Digital"
            assert "PS5" in main_mp.source_list
            assert "DVD" not in main_mp.source_list
            await main_mp.async_select_source("PS5")
            for mp in mps:
                assert mp._attr_translation_key in entity_strings["media_player"]

            # Selects (dedicated Input Source & Sound Mode controls + config selects)
            selects: list[Any] = []
            await setup_select(hass, entry, selects.extend)
            select_by_key = {
                (
                    e.entity_description.key
                    if hasattr(e, "entity_description")
                    else e._attr_translation_key
                ): e
                for e in selects
            }
            assert select_by_key["input_source"].current_option == "PS5"
            assert "Living Room TV" in select_by_key["input_source"].options
            await select_by_key["input_source"].async_select_option("Living Room TV")
            assert select_by_key["input_source"].current_option == "Living Room TV"

            assert select_by_key["zone_2_input_source"].current_option == "HEOS Music"
            assert "Main Zone Source" in select_by_key["zone_2_input_source"].options
            await select_by_key["zone_2_input_source"].async_select_option("Main Zone Source")

            assert select_by_key["sound_mode"].current_option == "Dolby Digital"
            await select_by_key["sound_mode"].async_select_option("Pure Direct")

            assert select_by_key["speaker_preset"].current_option == "preset_1"
            assert select_by_key["dirac_filter"].current_option == "slot_2"
            assert select_by_key["audyssey_multeq"].current_option == "reference"
            assert select_by_key["hdmi_output"].current_option == "monitor_1"
            await select_by_key["dirac_filter"].async_select_option("slot_3")

            for sel in selects:
                if hasattr(sel, "entity_description"):
                    tkey = sel.entity_description.translation_key
                    assert tkey in entity_strings["select"]
                    for opt in sel.entity_description.options or []:
                        assert opt in entity_strings["select"][tkey]["state"]
                else:
                    assert sel._attr_translation_key in entity_strings["select"]

            # RestoreEntity fallback for settings unavailable at startup (e.g. type=16 HTTP 500)
            sub_out = select_by_key["subwoofer_output"]
            assert sub_out.current_option is None
            sub_out._mock_last_state = type("State", (), {"state": "lfe_main"})()
            await sub_out.async_added_to_hass()
            assert sub_out.current_option == "lfe_main"
            # Live AVR state takes priority over restored state
            client.state.audio_eq.subwoofer_output = "lfe"
            assert sub_out.current_option == "lfe"

            # Switches
            switches: list[DenonX3800HSwitch] = []
            await setup_switch(hass, entry, switches.extend)
            switch_by_key = {e.entity_description.key: e for e in switches}
            assert switch_by_key["dynamic_eq"].is_on is True
            await switch_by_key["dynamic_eq"].async_turn_off()
            assert switch_by_key["subwoofer"].is_on is True
            await switch_by_key["subwoofer"].async_turn_off()
            assert switch_by_key["subwoofer"].is_on is False
            await switch_by_key["subwoofer"].async_turn_on()
            assert switch_by_key["subwoofer"].is_on is True
            for sw in switches:
                assert sw.entity_description.translation_key in entity_strings["switch"]

            # Numbers
            numbers: list[DenonX3800HNumber] = []
            await setup_number(hass, entry, numbers.extend)
            num_by_key = {e.entity_description.key: e for e in numbers}
            assert num_by_key["center_level"].native_value == 1.0
            assert num_by_key["subwoofer_1_level"].native_value == 0.0
            assert num_by_key["subwoofer_2_level"].native_value == 1.5
            assert num_by_key["subwoofer_3_level"].native_value == -1.0
            assert num_by_key["subwoofer_4_level"].native_value == -2.5
            await num_by_key["subwoofer_4_level"].async_set_native_value(3.5)
            await num_by_key["front_left_level"].async_set_native_value(-1.5)
            await num_by_key["front_dolby_left_level"].async_set_native_value(2.0)
            assert num_by_key["front_left_level"].native_value == -1.5
            assert num_by_key["front_dolby_left_level"].native_value == 2.0
            # Verify default-enabled core channels vs optional extra layout channels
            assert num_by_key["front_left_level"].entity_description.entity_registry_enabled_default is True
            assert num_by_key["front_dolby_right_level"].entity_description.entity_registry_enabled_default is True
            assert num_by_key["front_left_distance"].entity_description.entity_registry_enabled_default is True
            assert num_by_key["subwoofer_1_distance"].entity_description.entity_registry_enabled_default is True
            assert num_by_key["surround_back_left_level"].entity_description.entity_registry_enabled_default is False
            assert num_by_key["top_front_left_distance"].entity_description.entity_registry_enabled_default is False
            # Verify RestoreEntity fallback on NumberEntity
            fl_dist = num_by_key["front_left_distance"]
            assert fl_dist.native_value is None
            fl_dist._mock_last_state = type("State", (), {"state": "3.25"})()
            await fl_dist.async_added_to_hass()
            assert fl_dist.native_value == 3.25
            for num in numbers:
                assert num.entity_description.translation_key in entity_strings["number"]

            # Buttons
            buttons: list[DenonX3800HButton] = []
            await setup_button(hass, entry, buttons.extend)
            assert len(buttons) == 15
            btn_by_key = {e.entity_description.key: e for e in buttons}
            await btn_by_key["quick_select_1"].async_press()
            for btn in buttons:
                assert btn.entity_description.translation_key in entity_strings["button"]

            # Diagnostic sensors
            sensors: list[DenonX3800HSensor] = []
            await setup_sensor(hass, entry, sensors.extend)
            sen_by_key = {e.entity_description.key: e for e in sensors}
            assert sen_by_key["audio_format"].native_value == "Dolby Atmos"
            assert sen_by_key["audio_sample_rate"].native_value == "48 kHz"
            assert sen_by_key["audio_input_signal"].native_value == "3/4/.1"
            assert sen_by_key["telnet_status"].native_value == "connected"
            for sen in sensors:
                assert sen.entity_description.translation_key in entity_strings["sensor"]

            # Verify wire commands reached the Telnet server
            for _ in range(50):
                if "MSQUICK1" in server.received_commands:
                    break
                await asyncio.sleep(0.02)

            for expected in (
                "SIGAME",
                "SISAT/CBL",
                "Z2SOURCE",
                "MSPURE DIRECT",
                "PSDIRAC 3",
                "PSDYNEQ OFF",
                "PSSWR OFF",
                "PSSWR ON",
                "CVSW4 535",
                "MSQUICK1",
            ):
                assert expected in server.received_commands

            # Verify globally unique unique_ids across all platforms
            all_entities: list[Any] = mps + selects + switches + numbers + buttons + sensors
            unique_ids = [e._attr_unique_id for e in all_entities]
            assert len(unique_ids) == len(set(unique_ids))

            await coordinator.async_shutdown_client()
        finally:
            await server.stop()

    asyncio.run(_run())


def test_config_flow_and_entry_lifecycle() -> None:
    async def _run() -> None:
        server = MockDenonTelnetServer(responses={"PW?": ["PWON"]})
        await server.start()
        try:
            hass = HomeAssistant()

            flow = DenonX3800HConfigFlow()
            flow.hass = hass
            result = await flow.async_step_user(
                {
                    CONF_HOST: "127.0.0.1",
                    CONF_TELNET_PORT: server.port,
                    CONF_ZONE2: True,
                    CONF_ZONE3: False,
                }
            )
            assert result["type"] == "create_entry"
            assert "127.0.0.1" in result["title"]

            entry = ConfigEntry(
                entry_id="entry_test",
                unique_id=flow._unique_id,
                data=result["data"],
                options=result["options"],
            )
            hass.config_entries._entries.append(entry)

            assert await async_setup_entry(hass, entry) is True
            assert hass.services.has_service(DOMAIN, SERVICE_SEND_COMMAND)
            assert hass.services.has_service(DOMAIN, SERVICE_SELECT_QUICK_SELECT)

            # Wait for Telnet socket to connect
            coord = entry.runtime_data
            for _ in range(50):
                if coord.client.telnet_connected:
                    break
                await asyncio.sleep(0.02)
            assert coord.client.telnet_connected is True

            send_handler = hass.services._registered[(DOMAIN, SERVICE_SEND_COMMAND)]
            await send_handler(ServiceCall({"command": "SPPR 2"}))

            qs_handler = hass.services._registered[(DOMAIN, SERVICE_SELECT_QUICK_SELECT)]
            await qs_handler(ServiceCall({"quick_select": 3, "zone": 2}))

            for _ in range(50):
                if "Z2QUICK3" in server.received_commands:
                    break
                await asyncio.sleep(0.02)
            assert "SPPR 2" in server.received_commands
            assert "Z2QUICK3" in server.received_commands

            assert await async_unload_entry(hass, entry) is True
            assert not hass.services.has_service(DOMAIN, SERVICE_SEND_COMMAND)
            assert not hass.services.has_service(DOMAIN, SERVICE_SELECT_QUICK_SELECT)
        finally:
            await server.stop()

    asyncio.run(_run())


def test_frontend_card_registration_and_version_sync() -> None:
    """Bundled Lovelace card registers once, serves existing JS, and matches manifest version."""
    import json
    from pathlib import Path

    from custom_components.denon_x3800h.frontend import (
        CARD_FILENAME,
        CARD_STATIC_URL,
        CARD_VERSION,
        CARD_VERSIONED_URL,
        async_register_frontend,
    )
    from homeassistant.core import HomeAssistant

    base_dir = Path(__file__).resolve().parent.parent / "custom_components" / "denon_x3800h"
    manifest = json.loads((base_dir / "manifest.json").read_text(encoding="utf-8"))
    js_path = base_dir / "frontend" / CARD_FILENAME
    js_text = js_path.read_text(encoding="utf-8")

    assert manifest["version"] == CARD_VERSION
    assert js_path.is_file()
    assert f'CARD_VERSION = "{CARD_VERSION}"' in js_text
    assert 'customElements.define(CARD_TAG, DenonX3800HCard)' in js_text
    assert 'customElements.define(EDITOR_TAG, DenonX3800HCardEditor)' in js_text

    async def _run() -> None:
        hass = HomeAssistant()
        await async_register_frontend(hass)
        await async_register_frontend(hass)  # idempotent on second call

        assert len(hass._static_paths) == 1
        assert hass._static_paths[0].url_path == CARD_STATIC_URL
        assert hass._static_paths[0].path == str(js_path)
        assert hass._extra_js_urls == [CARD_VERSIONED_URL]

    asyncio.run(_run())
