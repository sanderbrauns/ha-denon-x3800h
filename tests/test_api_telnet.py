"""Tests for the Denon AVR-X3800H Telnet parser, live TCP push, and commands."""

from __future__ import annotations

import asyncio

import pytest

from custom_components.denon_x3800h.api import DenonCommandError, DenonX3800HClient
from tests.conftest import MockDenonTelnetServer, MockHTTPSession


def test_telnet_line_parser_core_and_zones() -> None:
    client = DenonX3800HClient("192.168.1.50", use_telnet=False)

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

    assert client.process_telnet_line("SISAT/CBL")
    assert client.state.zones[1].source_code == "SAT/CBL"

    assert client.process_telnet_line("MSDOLBY DIGITAL")
    assert client.state.zones[1].sound_mode == "Dolby Digital"

    # Quick select triggers should not overwrite sound_mode
    assert not client.process_telnet_line("MSQUICK1")
    assert client.state.zones[1].sound_mode == "Dolby Digital"

    # Zone 2 & Zone 3
    assert client.process_telnet_line("Z2ON")
    assert client.process_telnet_line("Z255")
    assert client.process_telnet_line("Z2MUON")
    assert client.process_telnet_line("Z2NET")
    assert not client.process_telnet_line("Z2QUICK2")
    assert client.state.zones[2].power is True
    assert client.state.zones[2].volume_raw == 55.0
    assert client.state.zones[2].muted is True
    assert client.state.zones[2].source_code == "NET"

    assert client.process_telnet_line("Z3ON")
    assert client.process_telnet_line("Z330")
    assert client.process_telnet_line("Z3MUOFF")
    assert client.process_telnet_line("Z3TUNER")
    assert client.state.zones[3].power is True
    assert client.state.zones[3].volume_raw == 30.0
    assert client.state.zones[3].muted is False
    assert client.state.zones[3].source_code == "TUNER"

    assert client.process_telnet_line("PWSTANDBY")
    assert client.state.system_power is False
    assert client.state.zones[1].power is False


def test_telnet_line_parser_x3800h_audio_video_and_4x_subs() -> None:
    client = DenonX3800HClient("192.168.1.50", use_telnet=False)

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

    assert client.process_telnet_line("PSCINEMA EQ.ON")
    assert client.state.audio_eq.cinema_eq is True

    assert client.process_telnet_line("PSDEH HIGH")
    assert client.state.audio_eq.dialogue_enhancer == "high"

    assert client.process_telnet_line("PSDIL ON")
    assert client.state.audio_eq.dialog_level_adjust is True
    assert client.process_telnet_line("PSDIL 525")
    assert client.state.audio_eq.dialog_level_db == 2.5

    assert client.process_telnet_line("PSRSTR HI")
    assert client.state.audio_eq.audio_restorer == "high"

    assert client.process_telnet_line("PSSWL ON")
    assert client.state.audio_eq.subwoofer_level_adjust is True

    # 4 independent subwoofer channel trims on AVR-X3800H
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

    # Video & utility
    assert client.process_telnet_line("VSMONI2")
    assert client.state.video_device.hdmi_output == "monitor_2"
    assert client.process_telnet_line("ECOAUTO")
    assert client.state.video_device.eco_mode == "auto"
    assert client.process_telnet_line("DIM DAR")
    assert client.state.video_device.dimmer == "dark"

    # Audio signal diagnostics
    assert client.process_telnet_line("SSINFAISFOR Dolby Atmos")
    assert client.process_telnet_line("SSINFAISFSV 48 kHz")
    assert client.process_telnet_line("SSINFAISSIG 3/4/.1")
    assert client.state.signal_info.audio_format == "Dolby Atmos"
    assert client.state.signal_info.audio_sample_rate == "48 kHz"
    assert client.state.signal_info.audio_input_signal == "3/4/.1"

    assert client.process_telnet_line("SSINFAISFSV NON")
    assert client.state.signal_info.audio_sample_rate is None


def test_live_telnet_push_and_commands() -> None:
    async def _run() -> None:
        server = MockDenonTelnetServer(
            responses={
                "PW?": ["PWON"],
                "ZM?": ["ZMON"],
                "MV?": ["MV505", "MVMAX 98"],
                "SPPR ?": ["SPPR 1"],
                "PSDIRAC ?": ["PSDIRAC 1"],
            }
        )
        await server.start()
        try:
            client = DenonX3800HClient(
                "127.0.0.1",
                telnet_port=server.port,
                use_telnet=True,
                command_spacing=0.0,
            )
            events: list[str | None] = []
            client.register_callback(lambda st: events.append(st.last_telnet_event))

            await client.async_start()

            # Wait for connection + initial responses
            for _ in range(50):
                if client.telnet_connected and client.state.audio_eq.dirac_filter == "slot_1":
                    break
                await asyncio.sleep(0.02)

            assert client.telnet_connected is True
            assert client.state.zones[1].volume_raw == 50.5
            assert client.state.audio_eq.speaker_preset == "preset_1"
            assert client.state.audio_eq.dirac_filter == "slot_1"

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

            # Send high-level commands and verify wire format
            await client.async_set_zone_volume_raw(1, 52.5)
            await client.async_set_speaker_preset("preset_2")
            await client.async_set_dirac_filter("slot_3")
            await client.async_set_subwoofer_level_db(3, -2.5)
            await client.async_select_quick_select(1, 2)
            await client.async_select_quick_select(2, 4)

            for _ in range(50):
                if "Z2QUICK4" in server.received_commands:
                    break
                await asyncio.sleep(0.02)

            assert "MV525" in server.received_commands
            assert "SPPR 2" in server.received_commands
            assert "PSDIRAC 3" in server.received_commands
            assert "CVSW3 475" in server.received_commands
            assert "MSQUICK2" in server.received_commands
            assert "Z2QUICK4" in server.received_commands

            await client.async_close()
            assert client.telnet_connected is False
        finally:
            await server.stop()

    asyncio.run(_run())


def test_http_fallback_when_telnet_disabled() -> None:
    async def _run() -> None:
        session = MockHTTPSession()
        client = DenonX3800HClient(
            "192.168.1.50",
            http_port=8080,
            use_telnet=False,
            session=session,
        )
        await client.async_set_speaker_preset("preset_2")
        await client.async_set_audyssey_multeq("reference")
        await client.async_set_hdmi_output("monitor_1")

        paths = [path for method, path, _ in session.requests if method == "GET"]
        assert "/goform/formiPhoneAppDirect.xml?SPPR%202" in paths
        assert "/goform/formiPhoneAppDirect.xml?PSMULTEQ%3AAUDYSSEY" in paths
        assert "/goform/formiPhoneAppDirect.xml?VSMONI1" in paths

        with pytest.raises(DenonCommandError):
            await client.async_set_subwoofer_level_db(5, 0.0)

        with pytest.raises(DenonCommandError):
            await client.async_select_quick_select(1, 9)

    asyncio.run(_run())
