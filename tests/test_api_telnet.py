"""Tests for the pure-Telnet Denon AVR/AVC-X3800H parser, live TCP push, and commands."""

from __future__ import annotations

import asyncio

import pytest

from custom_components.denon_x3800h.api import (
    DenonCommandError,
    DenonConnectionError,
    DenonX3800HClient,
)
from custom_components.denon_x3800h.const import WEB_AUDIO_GET, WEB_SPEAKERS_GET
from tests.conftest import MockDenonTelnetServer, MockHTTPSession


def test_telnet_line_parser_core_zones_and_custom_sources() -> None:
    client = DenonX3800HClient("192.168.2.193")

    assert client.process_telnet_line("PWON")
    assert client.state.system_power is True

    assert client.process_telnet_line("ZMON")
    assert client.state.zones[1].power is True

    assert client.process_telnet_line("MVMAX 85")
    assert client.state.zones[1].max_volume_raw == 85.0

    assert client.process_telnet_line("MV425")
    assert client.state.zones[1].volume_raw == 42.5
    assert client.state.zones[1].volume_level == 0.5
    assert client.state.zones[1].volume_db == -37.5

    assert client.process_telnet_line("MUON")
    assert client.state.zones[1].muted is True
    assert client.process_telnet_line("MUOFF")
    assert client.state.zones[1].muted is False

    # Custom renamed inputs via SSFUN & hidden inputs via SSSOD
    assert client.process_telnet_line("SSFUNSAT/CBL Living Room TV")
    assert client.process_telnet_line("SSFUNGAME PlayStation 5")
    assert not client.process_telnet_line("SSFUNEND")
    assert client.process_telnet_line("SSSODDVD DEL")
    assert client.process_telnet_line("SSSODSAT/CBL USE")
    assert not client.process_telnet_line("SSSODEND")
    assert client.state.sources["SAT/CBL"] == "Living Room TV"
    assert client.state.sources["GAME"] == "PlayStation 5"
    assert "DVD" in client.state.deleted_sources
    assert "SAT/CBL" not in client.state.deleted_sources

    assert client.process_telnet_line("SISAT/CBL")
    assert client.state.zones[1].source_code == "SAT/CBL"
    assert client.state.zone_source_label(1) == "Living Room TV"

    assert client.process_telnet_line("MSDOLBY DIGITAL")
    assert client.state.zones[1].sound_mode == "Dolby Digital"
    assert not client.process_telnet_line("MSQUICK1")
    assert client.state.zones[1].sound_mode == "Dolby Digital"

    assert client.process_telnet_line("SLP030")
    assert client.state.zones[1].sleep_timer_min == 30
    assert client.process_telnet_line("SLPOFF")
    assert client.state.zones[1].sleep_timer_min == 0

    # Zone 2 & Zone 3
    assert client.process_telnet_line("Z2ON")
    assert client.process_telnet_line("Z255")
    assert client.process_telnet_line("Z2MUON")
    assert client.process_telnet_line("Z2NET")
    assert client.process_telnet_line("Z2SLP060")
    assert not client.process_telnet_line("Z2QUICK2")
    assert client.state.zones[2].power is True
    assert client.state.zones[2].volume_raw == 55.0
    assert client.state.zones[2].muted is True
    assert client.state.zones[2].source_code == "NET"
    assert client.state.zones[2].sleep_timer_min == 60

    assert client.process_telnet_line("Z3ON")
    assert client.process_telnet_line("Z330")
    assert client.process_telnet_line("Z3MUOFF")
    assert client.process_telnet_line("Z3TUNER")
    assert client.process_telnet_line("Z3SLPOFF")
    assert client.state.zones[3].power is True
    assert client.state.zones[3].volume_raw == 30.0
    assert client.state.zones[3].muted is False
    assert client.state.zones[3].source_code == "TUNER"
    assert client.state.zones[3].sleep_timer_min == 0

    assert client.process_telnet_line("PWSTANDBY")
    assert client.state.system_power is False
    assert client.state.zones[1].power is False


def test_telnet_line_parser_x3800h_audio_video_and_4x_subs() -> None:
    client = DenonX3800HClient("192.168.2.193")

    assert client.process_telnet_line("SPPR 2")
    assert client.state.audio_eq.speaker_preset == "preset_2"

    assert client.process_telnet_line("PSMULTEQ:FLAT")
    assert client.state.audio_eq.audyssey_multeq == "flat"

    assert client.process_telnet_line("PSDIRAC 2")
    assert client.state.audio_eq.dirac_filter == "slot_2"

    assert client.process_telnet_line("PSDYNEQ ON")
    assert client.state.audio_eq.dynamic_eq is True

    assert client.process_telnet_line("PSDYNVOL LIT")
    assert client.state.audio_eq.dynamic_volume == "light"

    assert client.process_telnet_line("PSREFLEV 10")
    assert client.state.audio_eq.ref_level_offset == "10_db"

    assert client.process_telnet_line("PSLFC ON")
    assert client.state.audio_eq.audyssey_lfc is True
    assert client.process_telnet_line("PSCNTAMT 04")
    assert client.state.audio_eq.audyssey_lfc_containment == 4

    assert client.process_telnet_line("PSCINEMA EQ.ON")
    assert client.state.audio_eq.cinema_eq is True
    assert client.process_telnet_line("PSLOM ON")
    assert client.state.audio_eq.loudness_management is True
    assert client.process_telnet_line("PSSPV OFF")
    assert client.state.audio_eq.speaker_virtualizer is False

    assert client.process_telnet_line("PSTONE CTRL ON")
    assert client.state.audio_eq.tone_control is True
    assert client.process_telnet_line("PSBAS 53")
    assert client.state.audio_eq.bass_db == 3.0
    assert client.process_telnet_line("PSTRE 48")
    assert client.state.audio_eq.treble_db == -2.0

    assert client.process_telnet_line("PSDEH HIGH")
    assert client.state.audio_eq.dialogue_enhancer == "high"

    assert client.process_telnet_line("PSDIL ON")
    assert client.state.audio_eq.dialog_level_adjust is True
    assert client.process_telnet_line("PSDIL 525")
    assert client.state.audio_eq.dialog_level_db == 2.5

    assert client.process_telnet_line("PSRSTR HI")
    assert client.state.audio_eq.audio_restorer == "high"

    assert client.process_telnet_line("PSDELAY 120")
    assert client.state.audio_eq.audio_delay_ms == 120

    assert client.process_telnet_line("MNZST ON")
    assert client.state.audio_eq.all_zone_stereo is True

    assert client.process_telnet_line("PSSWR ON")
    assert client.state.audio_eq.subwoofer is True
    assert client.process_telnet_line("PSSWR OFF")
    assert client.state.audio_eq.subwoofer is False

    assert client.process_telnet_line("PSSWL ON")
    assert client.state.audio_eq.subwoofer_level_adjust is True

    # Center & 4 independent subwoofer channel trims
    assert client.process_telnet_line("CVC 515")
    assert client.state.audio_eq.center_level_db == 1.5
    assert client.process_telnet_line("CVSW 50")
    assert client.process_telnet_line("CVSW2 485")
    assert client.process_telnet_line("CVSW3 53")
    assert client.process_telnet_line("CVSW4 38")
    assert client.state.audio_eq.subwoofer_levels_db == {
        1: 0.0,
        2: -1.5,
        3: 3.0,
        4: -12.0,
    }

    # Video, HDMI Audio, Bluetooth Transmitter & System
    assert client.process_telnet_line("VSMONI2")
    assert client.state.video_device.hdmi_output == "monitor_2"
    assert client.process_telnet_line("VSVPMGAME")
    assert client.state.video_device.video_mode == "game"
    assert client.process_telnet_line("VSAUDIO TV")
    assert client.state.video_device.hdmi_audio_out == "tv"
    assert client.process_telnet_line("BTTX SP")
    assert client.state.video_device.bt_transmitter_mode == "bluetooth_and_speakers"
    assert client.process_telnet_line("ECOAUTO")
    assert client.state.video_device.eco_mode == "auto"
    assert client.process_telnet_line("DIM DAR")
    assert client.state.video_device.dimmer == "dark"
    assert client.process_telnet_line("STBY30M")
    assert client.state.video_device.auto_standby == "30_min"

    # Audio signal diagnostics
    assert client.process_telnet_line("SSINFAISFOR Dolby Atmos")
    assert client.process_telnet_line("SSINFAISFSV 48 kHz")
    assert client.process_telnet_line("SSINFAISSIG 3/4/.1")
    assert client.state.signal_info.audio_format == "Dolby Atmos"
    assert client.state.signal_info.audio_sample_rate == "48 kHz"
    assert client.state.signal_info.audio_input_signal == "3/4/.1"

    assert client.process_telnet_line("SSINFAISFSV NON")
    assert client.state.signal_info.audio_sample_rate is None


def test_live_telnet_probe_push_and_commands() -> None:
    async def _run() -> None:
        server = MockDenonTelnetServer(
            responses={
                "PW?": ["PWON"],
                "ZM?": ["ZMON"],
                "MV?": ["MV505", "MVMAX 98"],
                "SSFUN ?": ["SSFUNSAT/CBL Living Room TV", "SSFUNGAME PS5", "SSFUNEND"],
                "SSSOD ?": ["SSSODDVD DEL", "SSSODSAT/CBL USE", "SSSODEND"],
                "SPPR ?": ["SPPR 1"],
                "PSDIRAC ?": ["PSDIRAC 1"],
            }
        )
        await server.start()
        try:
            # Test config-flow probe
            probe_client = DenonX3800HClient("127.0.0.1", telnet_port=server.port)
            await probe_client.async_probe()
            assert probe_client.state.system_power is True

            # Test live persistent push connection
            client = DenonX3800HClient(
                "127.0.0.1",
                telnet_port=server.port,
                command_spacing=0.0,
            )
            events: list[str | None] = []
            client.register_callback(lambda st: events.append(st.last_telnet_event))

            await client.async_start()

            for _ in range(50):
                if (
                    client.telnet_connected
                    and client.state.audio_eq.dirac_filter == "slot_1"
                    and client.state.sources.get("SAT/CBL") == "Living Room TV"
                ):
                    break
                await asyncio.sleep(0.02)

            assert client.telnet_connected is True
            assert client.state.zones[1].volume_raw == 50.5
            assert client.state.sources["SAT/CBL"] == "Living Room TV"
            assert "DVD" in client.state.deleted_sources

            # Unsolicited push from receiver
            await server.push("MV60", "CVSW4 545", "VSMONIAUTO")
            for _ in range(50):
                if client.state.video_device.hdmi_output == "auto":
                    break
                await asyncio.sleep(0.02)

            assert client.state.zones[1].volume_raw == 60.0
            assert client.state.audio_eq.subwoofer_levels_db[4] == 4.5
            assert client.state.video_device.hdmi_output == "auto"
            assert "VSMONIAUTO" in events

            # Send high-level Telnet commands and verify exact wire format
            await client.async_set_zone_volume_raw(1, 52.5)
            await client.async_set_speaker_preset("preset_2")
            await client.async_set_dirac_filter("slot_3")
            await client.async_set_subwoofer_level_db(3, -2.5)
            await client.async_set_center_level_db(1.0)
            await client.async_set_tone_control(True)
            await client.async_set_bass_db(2.0)
            await client.async_set_treble_db(-1.0)
            await client.async_set_audyssey_lfc(True)
            await client.async_set_audyssey_lfc_containment(5)
            await client.async_set_loudness_management(True)
            await client.async_set_speaker_virtualizer(True)
            await client.async_set_audio_delay_ms(80)
            await client.async_set_all_zone_stereo(True)
            await client.async_set_video_mode("movie")
            await client.async_set_hdmi_audio_out("avr")
            await client.async_set_bt_transmitter_mode("bluetooth_only")
            await client.async_set_auto_standby("60_min")
            await client.async_set_sleep_timer(1, 45)
            await client.async_select_quick_select(1, 2)
            await client.async_select_quick_select(2, 4)

            for _ in range(50):
                if "Z2QUICK4" in server.received_commands:
                    break
                await asyncio.sleep(0.02)

            for expected in (
                "MV525",
                "SPPR 2",
                "PSDIRAC 3",
                "CVSW3 475",
                "CVC 51",
                "PSTONE CTRL ON",
                "PSBAS 52",
                "PSTRE 49",
                "PSLFC ON",
                "PSCNTAMT 05",
                "PSLOM ON",
                "PSSPV ON",
                "PSDELAY 080",
                "MNZST ON",
                "VSVPMMOVI",
                "VSAUDIO AMP",
                "BTTX BT",
                "STBY60M",
                "SLP045",
                "MSQUICK2",
                "Z2QUICK4",
            ):
                assert expected in server.received_commands

            with pytest.raises(DenonCommandError):
                await client.async_set_subwoofer_level_db(5, 0.0)

            with pytest.raises(DenonCommandError):
                await client.async_select_quick_select(1, 9)

            await client.async_close()
            assert client.telnet_connected is False

            with pytest.raises(DenonConnectionError):
                await client.async_send_command("PW?")
        finally:
            await server.stop()

    asyncio.run(_run())


def test_non_telnet_speaker_and_audyssey_extras() -> None:
    """Verify Subwoofer Output (LFE/LFE+Main), LPF for LFE, and Surround Level Compensation."""

    async def _run() -> None:
        session = MockHTTPSession()
        session.get_routes[f"{WEB_SPEAKERS_GET}?type=16"] = (
            200,
            '<?xml version="1.0" encoding="utf-8"?><SubwooferOutput><Value>2</Value></SubwooferOutput>',
        )
        session.get_routes[f"{WEB_SPEAKERS_GET}?type=17"] = (
            200,
            '<?xml version="1.0" encoding="utf-8"?><LPFforLFE><Value>120</Value></LPFforLFE>',
        )
        session.get_routes[f"{WEB_AUDIO_GET}?type=9"] = (
            200,
            '<?xml version="1.0" encoding="utf-8"?><Audyssey><SurroundLevelCompensation>2</SurroundLevelCompensation></Audyssey>',
        )
        session.get_routes[f"{WEB_SPEAKERS_GET}?type=4"] = (
            200,
            '<?xml version="1.0" encoding="utf-8"?>'
            '<Distances mode="normal"><Unit>1</Unit><List>'
            '<Speaker index="0" display="3">315</Speaker>'
            '<Speaker index="1" display="3">320</Speaker>'
            '<Speaker index="2" display="3">295</Speaker>'
            '<Speaker index="3" display="3">380</Speaker>'
            '<Speaker index="7" display="3">210</Speaker>'
            '<Speaker index="8" display="3">215</Speaker>'
            '<Speaker index="16" display="3">340</Speaker>'
            '<Speaker index="17" display="3">345</Speaker>'
            '</List></Distances>',
        )

        client = DenonX3800HClient("192.168.2.193", session=session)
        await client.async_refresh_web_extras()

        assert client.state.audio_eq.subwoofer_output == "lfe_main"
        assert client.state.audio_eq.lpf_for_lfe == "120_hz"
        assert client.state.audio_eq.surround_level_compensation == "medium"
        assert client.state.audio_eq.distance_unit == "m"
        assert client.state.audio_eq.channel_distances_m["front_left"] == 3.15
        assert client.state.audio_eq.channel_distances_m["front_right"] == 3.20
        assert client.state.audio_eq.channel_distances_m["center"] == 2.95
        assert client.state.audio_eq.channel_distances_m["subwoofer_1"] == 3.80
        assert client.state.audio_eq.channel_distances_m["surround_left"] == 2.10
        assert client.state.audio_eq.channel_distances_m["surround_right"] == 2.15
        assert client.state.audio_eq.channel_distances_m["front_dolby_left"] == 3.40
        assert client.state.audio_eq.channel_distances_m["front_dolby_right"] == 3.45

        session.requests.clear()
        await client.async_set_subwoofer_output("lfe")
        await client.async_set_lpf_for_lfe("80_hz")
        await client.async_set_surround_level_compensation("light")
        await client.async_set_channel_distance_m("front_left", 2.85)
        await client.async_set_channel_distance_m("front_dolby_right", 3.55)

        assert client.state.audio_eq.subwoofer_output == "lfe"
        assert client.state.audio_eq.lpf_for_lfe == "80_hz"
        assert client.state.audio_eq.surround_level_compensation == "light"
        assert client.state.audio_eq.channel_distances_m["front_left"] == 2.85
        assert client.state.audio_eq.channel_distances_m["front_dolby_right"] == 3.55

        paths = [p for _, p, _ in session.requests]
        assert any("ajax/speakers/set_config?type=16" in p and "SubwooferOutput" in p for p in paths)
        assert any("ajax/speakers/set_config?type=17" in p and "LPFforLFE" in p for p in paths)
        assert any(
            "ajax/audio/set_config?type=9" in p and "SurroundLevelCompensation" in p for p in paths
        )
        assert any(
            "ajax/speakers/set_config?type=4" in p and "index%3D%220%22%3E285" in p for p in paths
        )
        assert any(
            "ajax/speakers/set_config?type=4" in p and "index%3D%2217%22%3E355" in p for p in paths
        )

        # Verify Telnet CV channel parser for all speaker channels
        for line in (
            "CVFL 515",
            "CVFR 495",
            "CVC 52",
            "CVSL 48",
            "CVSR 485",
            "CVFDL 53",
            "CVFDR 525",
        ):
            assert client.process_telnet_line(line) is True
        assert client.state.audio_eq.channel_levels_db["front_left"] == 1.5
        assert client.state.audio_eq.channel_levels_db["front_right"] == -0.5
        assert client.state.audio_eq.channel_levels_db["center"] == 2.0
        assert client.state.audio_eq.center_level_db == 2.0
        assert client.state.audio_eq.channel_levels_db["surround_left"] == -2.0
        assert client.state.audio_eq.channel_levels_db["surround_right"] == -1.5
        assert client.state.audio_eq.channel_levels_db["front_dolby_left"] == 3.0
        assert client.state.audio_eq.channel_levels_db["front_dolby_right"] == 2.5

    asyncio.run(_run())
