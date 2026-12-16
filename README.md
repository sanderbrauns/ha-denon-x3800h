# Denon AVR-X3800H for Home Assistant

A self-contained, zero-external-dependency Home Assistant custom integration built specifically for the **Denon AVR-X3800H**.

It combines a persistent **Telnet (TCP port 23)** listener for instant, local push state updates with **HTTP AppCommand (`port 8080`)** XML queries for custom renamed inputs, multi-zone reconciliation, and audio/video signal diagnostics.

---

## Features

- **Zero third-party AVR library dependencies** — built directly on Python `asyncio` and Home Assistant's built-in `aiohttp` session.
- **Hybrid Local Push + Poll** — instant updates via Telnet with automatic exponential backoff reconnects, command pacing (60 ms), and seamless HTTP direct-command fallback (`/goform/formiPhoneAppDirect.xml`) if Telnet is unavailable or disabled.
- **Full Multi-Zone Media Players** — Main Zone, Zone 2, and Zone 3 (power, 0.5 dB precision volume, mute, custom-renamed input sources, hidden-source filtering, and Main Zone sound modes).
- **X3800H Audio & Room EQ Controls**:
  - **Speaker Preset** (`Preset 1` / `Preset 2` via `SPPR`)
  - **Audyssey MultEQ XT32** (`Reference`, `L/R Bypass`, `Flat`, `Off`)
  - **Dirac Live Filter Slots** (`Slot 1`, `Slot 2`, `Slot 3`, `Off` via `PSDIRAC`)
  - **Audyssey Dynamic EQ**, **Dynamic Volume**, **Reference Level Offset**, and **Cinema EQ**
  - **4× Independent Subwoofer Channel Trims** (`Subwoofer 1–4 Level`, `-12.0` to `+12.0 dB` in `0.5 dB` steps via `CVSW`–`CVSW4`) + **Subwoofer Level Adjust** toggle
  - **Dialogue Enhancer**, **Dialog Level Adjust**, **Dialog Level Trim**, and **Audio Restorer**
- **Video & Hardware Utility Controls**:
  - **HDMI Monitor Output** (`Auto / Dual`, `Monitor 1`, `Monitor 2` via `VSMONI`)
  - **Quick Select 1–4** buttons for Main Zone, Zone 2, and Zone 3
  - **Eco Mode**, **Display Dimmer**, **System Standby**, and **Refresh State**
- **Diagnostic Sensors**:
  - Audio Format, Sample Rate, Input Channels, Input Mode
  - Video Input Resolution, Output Resolution, HDR Format, Color Space
  - Telnet Connection Status (`Connected` / `Disconnected` / `Disabled`)
- **Custom Services**:
  - `denon_x3800h.send_command` — send any raw Denon AVR Control Protocol command
  - `denon_x3800h.select_quick_select` — trigger Quick Select 1–4 on any zone

---

## Receiver Prerequisites

On your Denon AVR-X3800H:

1. Assign a static IP / DHCP reservation on your router.
2. Open the AVR setup menu: **Network → Network Control → Always On**.
   - Without **Always On**, the receiver closes Telnet and HTTP ports when entering standby.
3. Note that Denon AVRs typically accept only **one simultaneous Telnet client** on TCP port 23. If another integration or control system is connected via Telnet, disable Telnet in the integration options (it will automatically use HTTP polling and HTTP direct commands).

---

## Installation

### Option 1: HACS (Custom Repository)

1. Open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add your repository URL with category **Integration**.
3. Search for **Denon AVR-X3800H** and click **Download**.
4. Restart Home Assistant.

### Option 2: Manual Installation

1. Copy `custom_components/denon_x3800h` into your Home Assistant `<config>/custom_components/` directory.
2. Restart Home Assistant.

---

## Configuration

1. Go to **Settings → Devices & Services → + Add Integration**.
2. Search for **Denon AVR-X3800H**.
3. Enter your receiver's IP address (default HTTP port `8080`, Telnet port `23`).
4. Toggle Telnet push updates and Zone 2 / Zone 3 entities as desired.

You can adjust Telnet, Zone 2/3, and the HTTP reconciliation interval at any time via **Configure**, or change the IP/ports via **Reconfigure**.

---

## Services

### `denon_x3800h.send_command`

Send any raw Denon protocol command (without trailing `\r`):

```yaml
action: denon_x3800h.send_command
data:
  command: "SPPR 2"
```

### `denon_x3800h.select_quick_select`

Trigger a Quick Select preset on Main Zone (`1`), Zone 2 (`2`), or Zone 3 (`3`):

```yaml
action: denon_x3800h.select_quick_select
data:
  quick_select: 1
  zone: 1
```

---

## Running Tests

```bash
pytest
```
