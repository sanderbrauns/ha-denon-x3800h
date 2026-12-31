# Denon AVR/AVC-X3800H for Home Assistant

A lightweight, zero-dependency, **Telnet-primary (TCP port 23)** Home Assistant custom integration for the **Denon AVR-X3800H / AVC-X3800H**.

Runs on a single persistent local Telnet connection for instant push updates with zero periodic HTTP polling, plus a targeted on-demand port `11080` helper for the X3800H speaker/Audyssey settings that Denon does not expose over Telnet (**Subwoofer Output**, **Low Pass Filter (LFE)**, **Surround Level Compensation**, and **Speaker Distances**).

---

## Features

- **Pure Local Push over Telnet (TCP port 23)** — instant state updates, automatic exponential backoff reconnect, and 60 ms command pacing.
- **Automatic Custom Input Discovery** — reads your custom renamed input labels via `SSFUN ?` and hidden inputs via `SSSOD ?` directly over Telnet, plus a **Show all input sources** option.
- **Multi-Zone Controls**:
  - **Main Zone**, **Zone 2**, and **Zone 3** `media_player` entities (power, 0.5 dB volume, mute, custom input sources, sound mode)
  - Dedicated **Input Source** (per zone) and **Sound Mode** dropdowns directly under **Controls**
  - **Quick Select 1–4** buttons per zone, **System Standby**, and **Sleep Timers** (`0–120 min`) per zone
- **X3800H Audio, Room EQ & Channel Controls**:
  - **Speaker Preset** (`SPPR 1/2`)
  - **Audyssey MultEQ XT32** (`PSMULTEQ`), **Dynamic EQ** (`PSDYNEQ`), **Dynamic Volume** (`PSDYNVOL`), **Reference Level Offset** (`PSREFLEV`), **Surround Level Compensation** (`Off`/`Light`/`Medium`/`Heavy`), **Audyssey LFC** (`PSLFC`), and **LFC Containment** (`PSCNTAMT 1–7`)
  - **Dirac Live Filter Slots** (`PSDIRAC 1/2/3/OFF`)
  - **Subwoofer On/Off** (`PSSWR ON/OFF`), **Subwoofer Output** (`LFE` / `LFE + Main`), **Low Pass Filter (LFE)** (`70–250 Hz`), **4× Independent Subwoofer Channel Trims** (`CVSW`–`CVSW4`), **All Speaker Channel Trims** (`CVFL`, `CVFR`, `CVC`, `CVSL`, `CVSR`, `CVFDL`, `CVFDR`, plus optional Surround Back / Height / Top channels), **Speaker Distance Sliders** (`0.00–18.00 m` via port `11080` `type=4`), **Subwoofer Level Adjust** (`PSSWL`), **Dialog Level & Adjust** (`PSDIL`), and **Reset Channel Levels** (`CVZRL`)
  - **Tone Control** (`PSTONE CTRL`), **Bass** (`PSBAS -6..+6 dB`), **Treble** (`PSTRE -6..+6 dB`), **Audio Delay** (`PSDELAY 0–500 ms`)
  - **Dialogue Enhancer** (`PSDEH`), **Audio Restorer** (`PSRSTR`), **Cinema EQ** (`PSCINEMA EQ`), **Loudness Management** (`PSLOM`), **Speaker Virtualizer** (`PSSPV`), **All Zone Stereo** (`MNZST`)
- **Video, Bluetooth & Device Controls**:
  - **HDMI Monitor Output** (`VSMONI`), **HDMI Video Mode** (`VSVPM`), **HDMI Audio Output** (`VSAUDIO`), **Bluetooth Transmitter** (`BTTX`)
  - **Eco Mode** (`ECO`), **Display Dimmer** (`DIM`), **Auto Standby** (`STBY`)
- **Diagnostic Sensors**:
  - Audio Format (`SSINFAISFOR`), Sample Rate (`SSINFAISFSV`), Audio Input Channels (`SSINFAISSIG`), and Telnet Connection status
- **Custom Services**:
  - `denon_x3800h.send_command` — send any raw Denon Telnet command
  - `denon_x3800h.select_quick_select` — trigger Quick Select 1–4 on any zone
- **Bundled Custom Lovelace Card (`custom:denon-x3800h-card`)**:
  - Automatically registered with Home Assistant — no manual Lovelace resource entry needed.
  - Tabbed AVR remote (**Main**, **Sub & Audio**, **Audyssey**, **Video & Sys**, **Zones**) with live header signal badges (Audio Format, Sample Rate, Input Channels, Speaker Preset, Sub status, Telnet dot) and a full **Visual Card Editor**.

---

## Dashboard Card Usage

After installing the integration and restarting Home Assistant (plus a hard browser refresh `Ctrl+Shift+R`), add **Denon AVR-X3800H Card** directly from the Dashboard **Add Card** picker, or configure via YAML:

```yaml
type: custom:denon-x3800h-card
entity: media_player.denon_avr_x3800h_192_168_2_193_main_zone # optional, auto-detects if omitted
name: Living Room AVR
default_tab: main # main | audio | audyssey | device | zones
subwoofers: 1 # 1..4 subwoofer level sliders
show_signal_badge: true
show_quick_sub: true
show_distances: true
show_audio_tab: true
show_audyssey_tab: true
show_device_tab: true
show_zones_tab: true
```

---

## Receiver Prerequisites

On your Denon AVR/AVC-X3800H:

1. Assign a static IP / DHCP reservation on your router.
2. Open the AVR setup menu: **Network → Network Control → Always On**.
3. Note that Denon AVRs accept only **one simultaneous Telnet client** on TCP port `23`. Ensure no other integration or control system is holding port `23` open.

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
