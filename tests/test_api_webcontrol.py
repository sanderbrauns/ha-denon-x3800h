"""Tests for the Denon AVC/AVR-X3800H Web Control (port 11080) API and 8080->11080 fallback."""

from __future__ import annotations

import asyncio

from custom_components.denon_x3800h.api import DenonX3800HClient
from custom_components.denon_x3800h.const import (
    URL_APP_COMMAND,
    WEB_AUDIO_GET,
    WEB_CONTROL_GET,
    WEB_GENERAL_GET,
    WEB_GLOBALS_GET,
    WEB_INFO_GET,
    WEB_OPTION_GET,
    WEB_VIDEO_GET,
)
from tests.conftest import MockHTTPSession


def _populate_web_control_routes(session: MockHTTPSession) -> None:
    """Populate MockHTTPSession with authentic Denon AVC-X3800H port 11080 XML responses."""
    session.get_routes[f"{WEB_GLOBALS_GET}?type=3"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><FriendlyName>Denon AVC-X3800H</FriendlyName>',
    )
    session.get_routes[f"{WEB_GLOBALS_GET}?type=4"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<listGlobals><MainZone><Power>1</Power></MainZone><Zone2><Power>3</Power></Zone2></listGlobals>",
    )
    session.get_routes[f"{WEB_GLOBALS_GET}?type=6"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<ZoneRename><MainZone>MAIN ZONE</MainZone><Zone2>ZONE2</Zone2></ZoneRename>",
    )
    session.get_routes[f"{WEB_GLOBALS_GET}?type=7"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<SourceList>"
        '<Zone zone="1" index="1">'
        '<Source index="1"><Name>Living Room TV</Name></Source>'
        '<Source index="3"><Name>Blu-ray</Name></Source>'
        '<Source index="5"><Name>PlayStation 5</Name></Source>'
        "</Zone>"
        '<Zone zone="2" index="19">'
        '<Source index="19"><Name>HEOS Music</Name></Source>'
        '<Source index="1"><Name>Living Room TV</Name></Source>'
        "</Zone>"
        "</SourceList>",
    )
    session.get_routes[f"{WEB_GLOBALS_GET}?type=8"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><SetupLock>2</SetupLock>',
    )
    session.get_routes[f"{WEB_GLOBALS_GET}?type=10"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><SpeakerPreset>2</SpeakerPreset>',
    )
    session.get_routes[f"{WEB_GLOBALS_GET}?type=12"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<listGlobals>"
        "<MainZone><Volume>485</Volume><VolumeScale>1</VolumeScale><VolumeLimit>70</VolumeLimit><Mute>2</Mute><Max>70</Max></MainZone>"
        "<Zone2><Volume>400</Volume><VolumeScale>1</VolumeScale><Mute>1</Mute><Max>80</Max></Zone2>"
        "</listGlobals>",
    )

    session.get_routes[f"{WEB_CONTROL_GET}?type=4"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        '<MainZone><SleepTimer>30</SleepTimer><HDMIVideoOutput display="3">2</HDMIVideoOutput></MainZone>',
    )
    session.get_routes[f"{WEB_CONTROL_GET}?type=5"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><Zone2><SleepTimer>0</SleepTimer></Zone2>',
    )
    session.get_routes[f"{WEB_CONTROL_GET}?type=8"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><Footer><SoundMode>Stereo</SoundMode></Footer>',
    )
    session.get_routes[f"{WEB_CONTROL_GET}?type=9"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<SoundModeSettings><Genre>2</Genre><SoundMode><List>"
        '<Item index="1" selected="1">Stereo</Item>'
        '<Item index="2" selected="2">Dolby Surround</Item>'
        '<Item index="3" selected="2">Auro-3D</Item>'
        "</List></SoundMode></SoundModeSettings>",
    )

    session.get_routes[f"{WEB_INFO_GET}?type=1"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        '<Information><Source>Living Room TV</Source><Signal>PCM</Signal><Video display="1"/><Sound>Stereo</Sound></Information>',
    )
    session.get_routes[f"{WEB_INFO_GET}?type=2"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<Audio>"
        '<InputSignal mode="channel_icon"><List><Speaker index="0">2</Speaker><Speaker index="1">2</Speaker><Speaker index="2">1</Speaker></List></InputSignal>'
        '<ActiveSpeaker><List><Speaker index="0">2</Speaker><Speaker index="1">2</Speaker><Speaker index="32">2</Speaker></List></ActiveSpeaker>'
        "<Audyssey><MultEQ>1</MultEQ><DynamicEQ>1</DynamicEQ><DynamicVolume>3</DynamicVolume></Audyssey>"
        "<DiracLive><Name>Movie Curve</Name></DiracLive>"
        "</Audio>",
    )
    session.get_routes[f"{WEB_INFO_GET}?type=3"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<Video>"
        "<Resolution><Input>4K24</Input><Output>4K24</Output></Resolution>"
        "<HDR><Input>Dolby Vision</Input><Output>Dolby Vision</Output></HDR>"
        "<ColorSpace><Input>YCbCr 4:2:2</Input><Output>YCbCr 4:2:2</Output></ColorSpace>"
        "<Colorimetry><Input>BT.2020</Input><Output>BT.2020</Output></Colorimetry>"
        "<PixelDepth><Input>12 bit</Input><Output>12 bit</Output></PixelDepth>"
        "<FRLRate><Input>40 Gbps</Input><Output>40 Gbps</Output></FRLRate>"
        "<ALLM>1</ALLM><QMS>2</QMS><QFT>1</QFT>"
        "</Video>",
    )

    session.get_routes[f"{WEB_OPTION_GET}?type=1"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<ListOptionMenu>"
        "<DialogEnhancer>1</DialogEnhancer>"
        "<ChannelLevelAdjust>1</ChannelLevelAdjust>"
        "<Tone>1</Tone>"
        "<Balance>1</Balance>"
        "<Subwoofer>1</Subwoofer>"
        "<DiracLive>1</DiracLive>"
        "<AudioDelay>1</AudioDelay>"
        "<TactileTransducer>1</TactileTransducer>"
        "<AllZoneSelect>1</AllZoneSelect>"
        "<BluetoothTransmitter>1</BluetoothTransmitter>"
        "<ChannelLevelMonitoring>1</ChannelLevelMonitoring>"
        "</ListOptionMenu>",
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=2"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><DialogEnhancer>3</DialogEnhancer>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=3"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<ChannelLevel><List>"
        '<Speaker index="0">15</Speaker>'
        '<Speaker index="1">20</Speaker>'
        '<Speaker index="2">-15</Speaker>'
        '<Speaker index="32">5</Speaker>'
        '<Speaker index="33">-30</Speaker>'
        "</List></ChannelLevel>",
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=4"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><Tone><Control>1</Control><Bass>2</Bass><Treble>-1</Treble></Tone>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=5"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><Balance>-3</Balance>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=6"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><Subwoofer><Enable>1</Enable><Level>25</Level></Subwoofer>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=7"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        '<DiracLive><Value>3</Value><Name index="0">Slot A</Name><Name index="1">Movie Curve</Name></DiracLive>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=8"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><AudioDelay><AutoLipSync>1</AutoLipSync><Adjust>45</Adjust><TvDelay>20</TvDelay></AudioDelay>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=9"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><TactileTransducerOption><TactileTransducer>1</TactileTransducer><Level>35</Level></TactileTransducerOption>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=11"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><AllZoneStereo><Enable>2</Enable></AllZoneStereo>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=12"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><BluetoothTransmitter><Output>0</Output><Level>-10</Level></BluetoothTransmitter>',
    )
    session.get_routes[f"{WEB_OPTION_GET}?type=14"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><ChannelLevelMonitoring>1</ChannelLevelMonitoring>',
    )

    session.get_routes[f"{WEB_AUDIO_GET}?type=4"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><SurroundParameter><CinemaEQ>1</CinemaEQ><LoudnessManagement>1</LoudnessManagement><SpeakerVirtualizer>2</SpeakerVirtualizer></SurroundParameter>',
    )
    session.get_routes[f"{WEB_AUDIO_GET}?type=5"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><Restorer>2</Restorer>',
    )
    session.get_routes[f"{WEB_AUDIO_GET}?type=9"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<Audyssey><MultEQ>1</MultEQ><DynamicEQ>1</DynamicEQ><ReferenceLevelOffset>5</ReferenceLevelOffset>"
        "<DynamicVolume>3</DynamicVolume><AudysseyLFC>1</AudysseyLFC><Containmentamount>4</Containmentamount></Audyssey>",
    )

    session.get_routes[f"{WEB_VIDEO_GET}?type=3"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><HDMISetup><HDMIPassThrough>1</HDMIPassThrough><HDMIControl>1</HDMIControl><ARC>1</ARC></HDMISetup>',
    )
    session.get_routes[f"{WEB_VIDEO_GET}?type=4"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><OutputSettings><HDMIVideoOutput>2</HDMIVideoOutput><VideoMode>2</VideoMode><HDMIUpscaler>1</HDMIUpscaler></OutputSettings>',
    )

    session.get_routes[f"{WEB_GENERAL_GET}?type=3"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><ECO><Mode>2</Mode></ECO>',
    )
    session.get_routes[f"{WEB_GENERAL_GET}?type=10"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><FrontDisplay><Dimmer>3</Dimmer></FrontDisplay>',
    )
    session.get_routes[f"{WEB_GENERAL_GET}?type=12"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?>'
        "<Information><Firmware><Version>1400-9120-8041-3085</Version></Firmware>"
        "<Audio><SampleRate>48 kHz</SampleRate><Format>PCM</Format></Audio></Information>",
    )
    session.get_routes[f"{WEB_GENERAL_GET}?type=17"] = (
        200,
        '<?xml version="1.0" encoding="utf-8"?><AutoStandby><MainZone>2</MainZone></AutoStandby>',
    )


def test_web_control_full_poll_and_setters() -> None:
    async def _run() -> None:
        session = MockHTTPSession()
        _populate_web_control_routes(session)

        client = DenonX3800HClient(
            "192.168.2.193",
            http_port=11080,
            use_telnet=False,
            session=session,
            web_spacing=0.0,
        )
        meta = await client.async_fetch_device_info()
        assert meta.friendly_name == "Denon AVC-X3800H"
        assert meta.model_name == "AVC-X3800H"
        assert meta.firmware_version == "1400-9120-8041-3085"

        state = await client.async_poll_http()
        assert state.http_api_mode == "web_control"
        assert state.zones[1].power is True
        assert state.zones[2].power is False
        assert state.zones[1].volume_raw == 48.5
        assert state.zones[1].max_volume_raw == 70.0
        assert state.zones[1].muted is False
        assert state.zones[2].muted is True
        assert state.zone_source_label(1) == "Living Room TV"
        assert state.available_sources(zone=1) == {
            "1": "Living Room TV",
            "3": "Blu-ray",
            "5": "PlayStation 5",
        }
        assert state.zone_source_label(2) == "HEOS Music"
        assert state.zones[1].sound_mode == "Stereo"
        assert state.zones[1].web_sound_modes == {
            "1": "Stereo",
            "2": "Dolby Surround",
            "3": "Auro-3D",
        }
        assert state.zones[1].sleep_timer_min == 30

        # Audio/EQ & Option Menu
        eq = state.audio_eq
        assert eq.speaker_preset == "preset_2"
        assert eq.dialogue_enhancer == "medium"
        assert eq.center_level_db == 1.5
        assert eq.subwoofer_levels_db == {1: 2.0, 2: -1.5, 3: 0.5, 4: -3.0}
        assert eq.tone_control is True
        assert eq.bass_db == 2.0
        assert eq.treble_db == -1.0
        assert eq.balance == -3
        assert eq.subwoofer_level_adjust is True
        assert eq.subwoofer_global_level_db == 2.5
        assert eq.dirac_filter == "slot_2"
        assert eq.dirac_active_name == "Movie Curve"
        assert eq.auto_lip_sync is True
        assert eq.audio_delay_ms == 45
        assert eq.tv_delay_ms == 20
        assert eq.tactile_transducer is True
        assert eq.tactile_transducer_level_db == 3.5
        assert eq.all_zone_stereo is False
        assert eq.bluetooth_transmitter_output == "bluetooth_and_speakers"
        assert eq.bluetooth_transmitter_level_db == -10.0
        assert eq.channel_level_monitoring is True
        assert eq.cinema_eq is True
        assert eq.loudness_management is True
        assert eq.speaker_virtualizer is False
        assert eq.audio_restorer == "low"
        assert eq.audyssey_multeq == "reference"
        assert eq.dynamic_eq is True
        assert eq.ref_level_offset == "5_db"
        assert eq.dynamic_volume == "light"
        assert eq.audyssey_lfc is True
        assert eq.audyssey_lfc_containment == 4

        # Video & General
        vd = state.video_device
        assert vd.hdmi_passthrough is True
        assert vd.hdmi_control is True
        assert vd.hdmi_arc is True
        assert vd.hdmi_output == "monitor_1"
        assert vd.video_mode == "game"
        assert vd.hdmi_upscaler is True
        assert vd.eco_mode == "auto"
        assert vd.dimmer == "dark"
        assert vd.auto_standby_main == "30_min"
        assert vd.setup_lock is False

        # Signal diagnostics
        si = state.signal_info
        assert si.audio_format == "PCM"
        assert si.audio_sample_rate == "48 kHz"
        assert si.audio_input_signal == "FL, FR"
        assert si.audio_active_speakers == "FL, FR, SW1"
        assert si.video_input_resolution == "4K24"
        assert si.video_output_resolution == "4K24"
        assert si.video_hdr == "Dolby Vision"
        assert si.video_output_hdr == "Dolby Vision"
        assert si.video_color_space == "YCbCr 4:2:2 / BT.2020"
        assert si.video_pixel_depth == "12 bit"
        assert si.video_frl_rate == "40 Gbps"
        assert si.video_allm is True
        assert si.video_qms is False
        assert si.video_qft is True

        # Exercise Web Control setters
        session.requests.clear()
        await client.async_select_source(1, "PlayStation 5")
        await client.async_select_sound_mode("Auro-3D")
        await client.async_set_tone_control(False)
        await client.async_set_bass_db(4.0)
        await client.async_set_tactile_transducer_level_db(1.5)
        await client.async_set_sleep_timer(1, 60)
        await client.async_set_video_mode("movie")
        await client.async_set_auto_standby_main("60_min")

        paths = [p for m, p, _ in session.requests if m == "GET"]
        assert any("ajax/globals/set_config?type=7" in p and "index%3D%225%22" in p for p in paths)
        assert any("ajax/control/set_config?type=4" in p and "SoundMode" in p for p in paths)
        assert any("ajax/option/set_config?type=4" in p and "Control" in p for p in paths)
        assert any("ajax/option/set_config?type=4" in p and "Bass" in p for p in paths)
        assert any("ajax/option/set_config?type=9" in p and "15" in p for p in paths)
        assert any("ajax/control/set_config?type=4" in p and "SleepTimer" in p for p in paths)
        assert any("ajax/video/set_config?type=4" in p and "VideoMode" in p for p in paths)
        assert any("ajax/general/set_config?type=17" in p and "AutoStandby" in p for p in paths)

    asyncio.run(_run())


def test_legacy_port_8080_auto_switches_to_web_control_on_empty_rx() -> None:
    """When port 8080 AppCommand.xml returns empty <rx/>, auto-switch to port 11080 Web Control."""

    async def _run() -> None:
        session = MockHTTPSession()
        session.post_routes[URL_APP_COMMAND] = (
            200,
            '<?xml version="1.0" encoding="utf-8"?><rx></rx>',
        )
        _populate_web_control_routes(session)

        client = DenonX3800HClient(
            "192.168.2.193",
            http_port=8080,
            use_telnet=False,
            session=session,
            web_spacing=0.0,
        )
        assert client.web_control_active is False

        state = await client.async_poll_http()
        assert client.web_control_active is True
        assert state.http_api_mode == "web_control"
        assert state.device.friendly_name == "Denon AVC-X3800H"
        assert state.zone_source_label(1) == "Living Room TV"

    asyncio.run(_run())
