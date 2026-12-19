# Denon AVR/AVC-X3800H for Home Assistant

A self-contained, zero-external-dependency Home Assistant custom integration built specifically for the **Denon AVR-X3800H / AVC-X3800H**.

It combines Denon's modern **Web Control API (`port 11080`, `/ajax/*`)** with a persistent **Telnet (`port 23`)** listener for instant, local push state updates (plus automatic fallback from legacy port `8080` AppCommand to port `11080` Web Control).

---

## Features

- **Zero third-party AVR library dependencies** — built directly on Python `asyncio` and Home Assistant's built-in `aiohttp` session.
- **Native Denon Web Control (`port 11080`) + Telnet Push (`port 23`)** — works on modern X3800H firmware where port `8080` `AppCommand.xml` returns empty `<rx/>`.
- **Multi-Zone Controls**:
  - **Main Zone**, **Zone 2**, and **Zone 3** `media_player` entities (power, 0.5 dB volume, mute, custom-renamed sources, live sound modes)
  - Dedicated **Input Source** (`Main Zone`, `Zone 2`, `Zone 3`) and **Sound Mode** `select` dropdowns directly under **Controls**
  - **Quick Select 1–4** buttons per zone, **System Standby**, and **Sleep Timers** (`0–120 min`) per zone
- **X3800H Audio, Room EQ & Channel Controls**:
  - **Speaker Preset** (`Preset 1` / `Preset 2`)
  - **Audyssey MultEQ XT32** (`Reference`, `L/R Bypass`, `Flat`, `Off`), **Dynamic EQ**, **Dynamic Volume**, **Reference Level Offset**, **Audyssey LFC**, and **LFC Containment Amount** (`1–7`)
  - **Dirac Live Filter Slots** (`Slot 1–3` / `Off`)
  - **4× Independent Subwoofer Channel Trims** (`Subwoofer 1–4 Level`), **Subwoofer Global Level & Toggle**, **Center Channel Level**, **Dialog Level & Adjust**, and **Reset Channel Levels** button
  - **Tone Control** (`On/Off`), **Bass** (`-6..+6 dB`), **Treble** (`-6..+6 dB`), **Balance** (`-12..+12`)
  - **Tactile Transducer** (`On/Off` + Level `-12..+12 dB`)
  - **Audio Delay** (`0–500 ms`) & **Auto Lip Sync**
  - **Dialogue Enhancer**, **Audio Restorer**, **Cinema EQ**, **Loudness Management**, **Speaker Virtualizer**
  - **All Zone Stereo**, **Bluetooth Transmitter Output & Level**, **Channel Level Monitoring**
- **Video, HDMI & System Controls**:
  - **HDMI Monitor Output** (`Auto / Dual`, `Monitor 1`, `Monitor 2`), **HDMI Video Mode** (`Auto`, `Game`, `Movie`, `Bypass`), **HDMI Upscaler**, **HDMI PassThrough**, **HDMI Control (CEC)**, **HDMI ARC**
  - **Eco Mode**, **Display Dimmer**, **Auto Standby (Main Zone)**, **Setup Lock**
- **Diagnostic Sensors**:
  - Audio Format, Sample Rate, Input Channels, Active Output Speakers, Input Mode, Active Dirac Filter Name, TV Lip Sync Delay
  - Video Input/Output Resolution, Input/Output HDR, Color Space + Colorimetry, Pixel Depth, FRL Rate, HDMI Gaming Features (`ALLM`, `QMS`, `QFT`)
  - Telnet Connection Status & HTTP API Mode

---

## Receiver Prerequisites

On your Denon AVR/AVC-X3800H:

1. Assign a static IP / DHCP reservation on your router.
2. Open the AVR setup menu: **Network → Network Control → Always On**.
3. Default ports: **Web Control = `11080`**, **Telnet = `23`**. If an existing Home Assistant entry was configured with port `8080`, it automatically switches to `11080` if `8080` returns an empty response.

---

## Installation

### HACS (Custom Repository)

1. Open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://github.com/sanderbrauns/ha-denon-x3800h` with category **Integration**.
3. Download **Denon AVR-X3800H** and restart Home Assistant.

### Manual

Copy `custom_components/denon_x3800h` into `<config>/custom_components/` and restart Home Assistant.

---

## Running Tests

```bash
pytest
```
