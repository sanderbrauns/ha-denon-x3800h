"""Tests for HA coordinator, entity platforms, manifest, and translations."""

from __future__ import annotations

import asyncio
from datetime import timedelta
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
    CONF_HTTP_PORT,
    CONF_TELNET_PORT,
    CONF_USE_HTTPS,
    CONF_USE_TELNET,
    CONF_ZONE2,
    CONF_ZONE3,
    DOMAIN,
    SERVICE_SELECT_QUICK_SELECT,
    SERVICE_SEND_COMMAND,
    URL_APP_COMMAND,
    URL_APP_COMMAND_0300,
    URL_DEVICE_INFO,
)
from custom_components.denon_x3800h.coordinator import DenonX3800HCoordinator
from custom_components.denon_x3800h.media_player import (
    DenonX3800HMediaPlayer,
    async_setup_entry as setup_media_player,
)
from custom_components.denon_x3800h.number import DenonX3800HNumber, async_setup_entry as setup_number
from custom_components.denon_x3800h.select import DenonX3800HSelect, async_setup_entry as setup_select
from custom_components.denon_x3800h.sensor import DenonX3800HSensor, async_setup_entry as setup_sensor
from custom_components.denon_x3800h.switch import DenonX3800HSwitch, async_setup_entry as setup_switch
from tests.conftest import MockHTTPSession
from tests.test_api_http import (
    SAMPLE_APP_0300_XML,
    SAMPLE_APP_COMMAND_XML,
    SAMPLE_DEVICE_INFO_XML,
)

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
    assert hacs["name"] == "Denon AVR-X3800H"
    assert strings == en


def test_all_platforms_and_translation_keys() -> None:
    async def _run() -> None:
        hass = HomeAssistant()
        session = MockHTTPSession()
        session.post_routes[URL_APP_COMMAND] = (200, SAMPLE_APP_COMMAND_XML)
        session.post_routes[URL_APP_COMMAND_0300] = (200, SAMPLE_APP_0300_XML)

        client = DenonX3800HClient(
            "192.168.1.50", http_port=8080, use_telnet=False, session=session
        )
        coordinator = DenonX3800HCoordinator(
            hass,
            client,
            entry_id="entry_1",
            unique_id="0005cdaabbcc",
            update_interval=timedelta(seconds=60),
            zone2_enabled=True,
            zone3_enabled=True,
        )
        await coordinator.async_config_entry_first_refresh()

        # Simulate Telnet push for X3800H-specific settings
        client.process_telnet_line("SPPR 1")
        client.process_telnet_line("PSDIRAC 2")
        client.process_telnet_line("PSMULTEQ:AUDYSSEY")
        client.process_telnet_line("PSDYNEQ ON")
        client.process_telnet_line("CVSW 50")
        client.process_telnet_line("CVSW2 515")
        client.process_telnet_line("CVSW3 49")
        client.process_telnet_line("CVSW4 475")
        client.process_telnet_line("VSMONI1")
        coordinator.async_set_updated_data(client.state)

        entry = type("FakeEntry", (), {"runtime_data": coordinator})()
        strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
        entity_strings = strings["entity"]

        # Media players
        mps: list[DenonX3800HMediaPlayer] = []
        await setup_media_player(hass, entry, mps.extend)
        assert len(mps) == 3
        main_mp = mps[0]
        assert main_mp.state == "on"
        assert main_mp.source == "Apple TV"
        assert main_mp.sound_mode == "Dolby Digital"
        assert main_mp.extra_state_attributes["video_hdr"] == "Dolby Vision"
        await main_mp.async_select_source("PS5")
        assert any("SIGAME" in path for _, path, _ in session.requests)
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
        assert "Apple TV" in select_by_key["input_source"].options
        await select_by_key["input_source"].async_select_option("Apple TV")
        assert any("SISAT%2FCBL" in path for _, path, _ in session.requests)
        assert select_by_key["input_source"].current_option == "Apple TV"

        assert select_by_key["zone_2_input_source"].current_option == "HEOS Music"
        assert "Main Zone Source" in select_by_key["zone_2_input_source"].options
        await select_by_key["zone_2_input_source"].async_select_option("Main Zone Source")
        assert any("Z2SOURCE" in path for _, path, _ in session.requests)

        assert select_by_key["sound_mode"].current_option == "Dolby Digital"
        await select_by_key["sound_mode"].async_select_option("Pure Direct")
        assert any("MSPURE%20DIRECT" in path for _, path, _ in session.requests)

        assert select_by_key["speaker_preset"].current_option == "preset_1"
        assert select_by_key["dirac_filter"].current_option == "slot_2"
        assert select_by_key["audyssey_multeq"].current_option == "reference"
        assert select_by_key["hdmi_output"].current_option == "monitor_1"
        await select_by_key["dirac_filter"].async_select_option("slot_3")
        assert any("PSDIRAC%203" in path for _, path, _ in session.requests)
        for sel in selects:
            if hasattr(sel, "entity_description"):
                tkey = sel.entity_description.translation_key
                assert tkey in entity_strings["select"]
                for opt in sel.entity_description.options or []:
                    assert opt in entity_strings["select"][tkey]["state"]
            else:
                assert sel._attr_translation_key in entity_strings["select"]

        # Switches
        switches: list[DenonX3800HSwitch] = []
        await setup_switch(hass, entry, switches.extend)
        switch_by_key = {e.entity_description.key: e for e in switches}
        assert switch_by_key["dynamic_eq"].is_on is True
        await switch_by_key["dynamic_eq"].async_turn_off()
        assert any("PSDYNEQ%20OFF" in path for _, path, _ in session.requests)
        for sw in switches:
            assert sw.entity_description.translation_key in entity_strings["switch"]

        # Numbers (4x subwoofers + dialog level)
        numbers: list[DenonX3800HNumber] = []
        await setup_number(hass, entry, numbers.extend)
        num_by_key = {e.entity_description.key: e for e in numbers}
        assert num_by_key["subwoofer_1_level"].native_value == 0.0
        assert num_by_key["subwoofer_2_level"].native_value == 1.5
        assert num_by_key["subwoofer_3_level"].native_value == -1.0
        assert num_by_key["subwoofer_4_level"].native_value == -2.5
        await num_by_key["subwoofer_4_level"].async_set_native_value(3.5)
        assert any("CVSW4%20535" in path for _, path, _ in session.requests)
        for num in numbers:
            assert num.entity_description.translation_key in entity_strings["number"]

        # Buttons (Quick Select 1-4 for Zones 1, 2, 3 + System Standby + Reset Channels + Refresh)
        buttons: list[DenonX3800HButton] = []
        await setup_button(hass, entry, buttons.extend)
        assert len(buttons) == 15
        btn_by_key = {e.entity_description.key: e for e in buttons}
        await btn_by_key["quick_select_1"].async_press()
        assert any("MSQUICK1" in path for _, path, _ in session.requests)
        for btn in buttons:
            assert btn.entity_description.translation_key in entity_strings["button"]

        # Diagnostic sensors
        sensors: list[DenonX3800HSensor] = []
        await setup_sensor(hass, entry, sensors.extend)
        sen_by_key = {e.entity_description.key: e for e in sensors}
        assert sen_by_key["audio_format"].native_value == "Dolby TrueHD + Atmos"
        assert sen_by_key["audio_sample_rate"].native_value == "48 kHz"
        assert sen_by_key["video_hdr"].native_value == "Dolby Vision"
        assert sen_by_key["telnet_status"].native_value == "disabled"
        for sen in sensors:
            assert sen.entity_description.translation_key in entity_strings["sensor"]

        # Verify unique_ids are globally unique across all platforms
        all_entities: list[Any] = mps + selects + switches + numbers + buttons + sensors
        unique_ids = [e._attr_unique_id for e in all_entities]
        assert len(unique_ids) == len(set(unique_ids))

    asyncio.run(_run())


def test_config_flow_and_entry_lifecycle(monkeypatch: Any) -> None:
    async def _run() -> None:
        hass = HomeAssistant()
        session = MockHTTPSession()
        session.get_routes[URL_DEVICE_INFO] = (200, SAMPLE_DEVICE_INFO_XML)
        session.post_routes[URL_APP_COMMAND] = (200, SAMPLE_APP_COMMAND_XML)
        session.post_routes[URL_APP_COMMAND_0300] = (200, SAMPLE_APP_0300_XML)

        import custom_components.denon_x3800h as init_mod
        import custom_components.denon_x3800h.config_flow as cf_mod

        monkeypatch.setattr(cf_mod, "async_get_clientsession", lambda _h, verify_ssl=False: session)
        monkeypatch.setattr(
            init_mod, "async_get_clientsession", lambda _h, verify_ssl=False: session
        )

        # Config flow user step
        flow = DenonX3800HConfigFlow()
        flow.hass = hass
        result = await flow.async_step_user(
            {
                CONF_HOST: "192.168.1.50",
                CONF_HTTP_PORT: 8080,
                CONF_TELNET_PORT: 23,
                CONF_USE_TELNET: False,
                CONF_USE_HTTPS: False,
                CONF_ZONE2: True,
                CONF_ZONE3: False,
            }
        )
        assert result["type"] == "create_entry"
        assert result["title"] == "Living Room X3800H"
        assert flow._unique_id == "0005cdaabbcc"

        # Entry setup + custom services + unload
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

        send_handler = hass.services._registered[(DOMAIN, SERVICE_SEND_COMMAND)]
        await send_handler(ServiceCall({"command": "SPPR 2"}))
        assert any("SPPR%202" in path for _, path, _ in session.requests)

        qs_handler = hass.services._registered[(DOMAIN, SERVICE_SELECT_QUICK_SELECT)]
        await qs_handler(ServiceCall({"quick_select": 3, "zone": 2}))
        assert any("Z2QUICK3" in path for _, path, _ in session.requests)

        assert await async_unload_entry(hass, entry) is True
        assert not hass.services.has_service(DOMAIN, SERVICE_SEND_COMMAND)
        assert not hass.services.has_service(DOMAIN, SERVICE_SELECT_QUICK_SELECT)

    asyncio.run(_run())

