"""Tests for Denon AVR-X3800H HTTP AppCommand.xml & AppCommand0300.xml client."""

from __future__ import annotations

import asyncio

import pytest

from custom_components.denon_x3800h.api import (
    DenonCommandError,
    DenonConnectionError,
    DenonX3800HClient,
)
from custom_components.denon_x3800h.const import (
    URL_APP_COMMAND,
    URL_APP_COMMAND_0300,
    URL_DEVICE_INFO,
)
from tests.conftest import MockHTTPSession

SAMPLE_DEVICE_INFO_XML = """<?xml version="1.0" encoding="utf-8"?>
<Device_Info>
  <ModelName>AVR-X3800H</ModelName>
  <MacAddress>00:05:CD:AA:BB:CC</MacAddress>
  <FirmwareVersion>1400-9120-8041-3085</FirmwareVersion>
</Device_Info>
"""

SAMPLE_APP_COMMAND_XML = """<?xml version="1.0" encoding="utf-8"?>
<rx>
  <cmd id="1">
    <zone1><power>ON</power></zone1>
    <zone2><power>OFF</power></zone2>
    <zone3><power>ON</power></zone3>
  </cmd>
  <cmd id="1">
    <zone1><source>CBL/SAT</source></zone1>
    <zone2><source>NET</source></zone2>
    <zone3><source>TUNER</source></zone3>
  </cmd>
  <cmd id="1">
    <zone1><volume><value>455</value><limit>85</limit></volume></zone1>
    <zone2><volume><value>35</value></volume></zone2>
    <zone3><volume><dispvalue>-30.0</dispvalue></volume></zone3>
  </cmd>
  <cmd id="1">
    <zone1><mute>OFF</mute></zone1>
    <zone2><mute>ON</mute></zone2>
    <zone3><mute>OFF</mute></zone3>
  </cmd>
  <cmd id="1">
    <surround>DOLBY DIGITAL</surround>
  </cmd>
  <cmd id="1">
    <functionrename>
      <list>
        <rename><name>CBL/SAT</name><rename>Apple TV</rename></rename>
        <rename><name>GAME</name><rename>PS5</rename></rename>
        <rename><name>DVD</name><rename>DVD</rename></rename>
      </list>
    </functionrename>
  </cmd>
  <cmd id="1">
    <functiondelete>
      <list>
        <item><name>DVD</name><use>0</use></item>
        <item><name>GAME</name><use>1</use></item>
      </list>
    </functiondelete>
  </cmd>
  <cmd id="1"><ecomode>AUTO</ecomode></cmd>
  <cmd id="1"><dimmer>DARK</dimmer></cmd>
  <cmd id="1"><friendlyname>Living Room X3800H</friendlyname></cmd>
</rx>
"""

SAMPLE_APP_0300_XML = """<?xml version="1.0" encoding="utf-8"?>
<rx>
  <cmd id="3">
    <name>GetAudioInfo</name>
    <list>
      <param name="inputmode">HDMI</param>
      <param name="format">Dolby TrueHD + Atmos</param>
      <param name="fs">48 kHz</param>
      <param name="sigchannel">3/4/.1</param>
    </list>
  </cmd>
  <cmd id="3">
    <name>GetVideoInfo</name>
    <list>
      <param name="inputres">4K/60Hz</param>
      <param name="outputres">4K/60Hz</param>
      <param name="colorspace">BT.2020</param>
      <param name="hdr">Dolby Vision</param>
    </list>
  </cmd>
</rx>
"""


def test_fetch_device_info_and_poll_http() -> None:
    async def _run() -> None:
        session = MockHTTPSession()
        session.get_routes[URL_DEVICE_INFO] = (200, SAMPLE_DEVICE_INFO_XML)
        session.post_routes[URL_APP_COMMAND] = (200, SAMPLE_APP_COMMAND_XML)
        session.post_routes[URL_APP_COMMAND_0300] = (200, SAMPLE_APP_0300_XML)

        client = DenonX3800HClient(
            "192.168.1.50", http_port=8080, use_telnet=False, session=session
        )
        meta = await client.async_fetch_device_info()
        assert meta.friendly_name == "Living Room X3800H"
        assert meta.model_name == "AVR-X3800H"
        assert meta.mac_address == "00:05:CD:AA:BB:CC"
        assert meta.firmware_version == "1400-9120-8041-3085"

        state = await client.async_poll_http()
        assert state.zones[1].power is True
        assert state.zones[1].source_code == "SAT/CBL"
        assert state.source_label(state.zones[1].source_code) == "Apple TV"
        assert state.zones[1].volume_raw == 45.5
        assert state.zones[1].max_volume_raw == 85.0
        assert state.zones[1].muted is False
        assert state.zones[1].sound_mode == "Dolby Digital"

        assert state.zones[2].power is False
        assert state.zones[2].source_code == "NET"
        assert state.zones[2].volume_raw == 35.0
        assert state.zones[2].muted is True

        assert state.zones[3].power is True
        assert state.zones[3].volume_raw == 50.0  # -30.0 dB -> 50.0 raw
        assert state.zones[3].source_code == "TUNER"

        assert "DVD" in state.deleted_sources
        assert "DVD" not in state.available_sources()
        assert state.available_sources()["GAME"] == "PS5"

        assert state.video_device.eco_mode == "auto"
        assert state.video_device.dimmer == "dark"

        assert state.signal_info.audio_input_mode == "HDMI"
        assert state.signal_info.audio_format == "Dolby TrueHD + Atmos"
        assert state.signal_info.audio_sample_rate == "48 kHz"
        assert state.signal_info.audio_input_signal == "3/4/.1"
        assert state.signal_info.video_input_resolution == "4K/60Hz"
        assert state.signal_info.video_output_resolution == "4K/60Hz"
        assert state.signal_info.video_color_space == "BT.2020"
        assert state.signal_info.video_hdr == "Dolby Vision"

    asyncio.run(_run())


def test_http_poll_survives_app0300_failure() -> None:
    async def _run() -> None:
        session = MockHTTPSession()
        session.post_routes[URL_APP_COMMAND] = (200, SAMPLE_APP_COMMAND_XML)
        session.post_routes[URL_APP_COMMAND_0300] = (503, "Service Unavailable")

        client = DenonX3800HClient(
            "192.168.1.50", http_port=8080, use_telnet=False, session=session
        )
        state = await client.async_poll_http()
        assert state.zones[1].power is True

    asyncio.run(_run())


def test_http_errors() -> None:
    async def _run() -> None:
        session = MockHTTPSession()
        session.post_routes[URL_APP_COMMAND] = (500, "Internal Server Error")
        client = DenonX3800HClient(
            "192.168.1.50", http_port=8080, use_telnet=False, session=session
        )
        with pytest.raises(DenonConnectionError):
            await client.async_poll_http()

        session.post_routes[URL_APP_COMMAND] = (200, "<broken><xml>")
        with pytest.raises(DenonCommandError):
            await client.async_poll_http()

    asyncio.run(_run())


def test_real_x3800h_padded_rename_delete_and_direct_zone_source() -> None:
    """Verify real Denon HEOS AVR AppCommand XML layout with flat zone tags & padded <list> tags."""
    real_x3800h_xml = """<?xml version="1.0" encoding="utf-8"?>
    <rx>
      <cmd id="1">
        <zone1>ON</zone1>
        <zone2>OFF</zone2>
        <zone3>OFF</zone3>
      </cmd>
      <cmd id="1">
        <zone1>TV AUDIO    </zone1>
        <zone2>MEDIA PLAYER</zone2>
      </cmd>
      <cmd id="1">
        <zone1><value>44.5</value><dispvalue>-35.5</dispvalue><limit>85</limit></zone1>
        <zone2><dispvalue>-40.0</dispvalue></zone2>
      </cmd>
      <cmd id="1">
        <zone1>off</zone1>
        <zone2>on</zone2>
      </cmd>
      <cmd id="1"><surround>AUTO</surround></cmd>
      <cmd id="1">
        <functionrename>
          <list>
            <name>CBL/SAT     </name>
            <rename>KPN Box     </rename>
          </list>
          <list>
            <name>TV AUDIO    </name>
            <rename>LG OLED     </rename>
          </list>
          <list>
            <name>MEDIA PLAYER</name>
            <rename>Shield TV   </rename>
          </list>
          <list>
            <name>BLU-RAY     </name>
            <rename>UHD Player  </rename>
          </list>
          <list>
            <name>AUX 1       </name>
            <rename>Nintendo    </rename>
          </list>
        </functionrename>
      </cmd>
      <cmd id="1">
        <functiondelete>
          <list>
            <name>DVD         </name>
            <use>0</use>
          </list>
          <list>
            <name>TV AUDIO    </name>
            <use>1</use>
          </list>
          <list>
            <name>PHONO       </name>
            <delete>1</delete>
          </list>
        </functiondelete>
      </cmd>
      <cmd id="1"><ecomode>AUTO</ecomode></cmd>
      <cmd id="1"><dimmer>DIM</dimmer></cmd>
      <cmd id="1"><friendlyname>Denon X3800H</friendlyname></cmd>
    </rx>
    """

    async def _run() -> None:
        session = MockHTTPSession()
        session.post_routes[URL_APP_COMMAND] = (200, real_x3800h_xml)
        session.post_routes[URL_APP_COMMAND_0300] = (503, "")

        client = DenonX3800HClient(
            "192.168.1.50", http_port=8080, use_telnet=False, session=session
        )
        state = await client.async_poll_http()

        assert state.zones[1].power is True
        assert state.zones[2].power is False
        assert state.zones[3].power is False
        assert state.zones[1].volume_raw == 44.5
        assert state.zones[1].max_volume_raw == 85.0
        assert state.zones[2].volume_raw == 40.0
        assert state.zones[1].muted is False
        assert state.zones[2].muted is True
        assert state.zones[1].sound_mode == "Auto"

        assert state.zones[1].source_code == "TV"
        assert state.source_label(state.zones[1].source_code) == "LG OLED"
        assert state.zones[2].source_code == "MPLAY"
        assert state.source_label(state.zones[2].source_code) == "Shield TV"

        avail = state.available_sources(zone=1)
        assert avail["SAT/CBL"] == "KPN Box"
        assert avail["TV"] == "LG OLED"
        assert avail["MPLAY"] == "Shield TV"
        assert avail["BD"] == "UHD Player"
        assert avail["AUX1"] == "Nintendo"
        assert "USB/IPOD" in avail
        assert "DVD" not in avail
        assert "PHONO" not in avail

        # Zone 2 includes Main Zone Source follow option
        z2_avail = state.available_sources(zone=2)
        assert z2_avail["SOURCE"] == "Main Zone Source"

        # show_all_sources includes hidden/deleted inputs
        state.show_all_sources = True
        all_avail = state.available_sources(zone=1)
        assert "DVD" in all_avail
        assert "PHONO" in all_avail

    asyncio.run(_run())

