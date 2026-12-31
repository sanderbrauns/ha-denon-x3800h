# Project Status — Denon AVR/AVC-X3800H Home Assistant Integration

- **Repository:** `https://github.com/sanderbrauns/ha-denon-x3800h`
- **Current Version:** `3.4.0` (`main`, synced with `origin/main`)
- **Domain:** `denon_x3800h` (`iot_class: local_push`, zero external pip dependencies)
- **Test Suite:** 52/52 unit tests passing (`pytest`)

---

## 1. Current Architecture

The integration uses a **Telnet-primary, local-push architecture** with a minimal, on-demand HTTP helper strictly for 3 X3800H settings that Denon does not expose over Telnet.

```
Home Assistant Entities (65 total across 6 platforms)
        │
        ▼
DenonX3800HCoordinator  (coordinator.py — push-driven, update_interval=None)
        │
        ▼
DenonX3800HClient       (api.py — single client managing ReceiverState)
   ├── Primary: Persistent TCP Telnet (port 23)
   │     • Real-time push listener with exponential backoff reconnect (2s–60s)
   │     • Serialized command lock with 60 ms pacing (TELNET_COMMAND_SPACING)
   │     • Full initial state query + custom source discovery (SSFUN ? / SSSOD ?)
   └── Targeted Helper: Denon Web Control HTTP (port 11080, serialized, NO polling loop)
         • /ajax/speakers/{get,set}_config?type=4   → Speaker Distances (0.00–18.00 m, all channels)
         • /ajax/speakers/{get,set}_config?type=16  → Subwoofer Output (LFE / LFE + Main)
         • /ajax/speakers/{get,set}_config?type=17  → Low Pass Filter for LFE (70–250 Hz)
         • /ajax/audio/{get,set}_config?type=9      → Surround Level Compensation
         (Queried only on Telnet connect & Refresh State; written on demand.)
```

### Module Layout (`custom_components/denon_x3800h/`)

| File | Responsibility |
| --- | --- |
| `__init__.py` | Entry setup/unload, reload listener, service registration (`send_command`, `select_quick_select`) |
| `api.py` | Async Telnet (port 23) push/command engine + targeted 3-endpoint port 11080 helper |
| `state.py` | Typed dataclasses (`ReceiverState`, `ZoneState`, `AudioEqState`, `VideoDeviceState`, `SignalInfoState`) + volume/trim/tone codecs |
| `const.py` | Protocol constants, command/enum maps, `TELNET_INIT_QUERIES`, source aliases |
| `coordinator.py` | Push-only `DataUpdateCoordinator[ReceiverState]` (zero periodic polling) |
| `config_flow.py` | UI setup (with live TCP port 23 probe), Reconfigure flow, and Options flow |
| `entity.py` | Shared `DenonX3800HEntity` base class & `DeviceInfo` |
| `media_player.py` | Main Zone, Zone 2, Zone 3 media players |
| `select.py` | Input Source & Sound Mode controls + audio, EQ, video, Bluetooth & standby selects |
| `switch.py` | Audio/EQ toggles (Dynamic EQ, LFC, Cinema EQ, Loudness, Virtualizer, Tone, Dialog/Sub adjust, All Zone Stereo) |
| `number.py` | 4× Subwoofer trims, Center/Dialog trims, Bass/Treble, Audio Delay, LFC Containment, Sleep Timers |
| `button.py` | Quick Select 1–4 per zone, System Standby, Reset Channel Levels, Refresh State |
| `sensor.py` | Audio Format, Sample Rate, Input Channels, Telnet Connection status |
| `strings.json` / `translations/en.json` | Complete UI & entity translations (verified identical in tests) |
| `services.yaml` | Service definitions for `denon_x3800h.send_command` and `denon_x3800h.select_quick_select` |
| `frontend.py` | Registers static path + `add_extra_js_url` for the bundled Lovelace card |
| `frontend/denon-x3800h-card.js` | Self-contained Web Component custom card (`custom:denon-x3800h-card`) + visual GUI editor |

---

## 2. What Is Finished

- **HACS-ready repository & packaging:** `hacs.json`, `manifest.json` (`v3.4.0`), `pyproject.toml`, `.gitignore`, pushed to GitHub (`sanderbrauns/ha-denon-x3800h`).
- **Config, Reconfigure & Options flows:** Live Telnet probe during setup, reconfigure without removing entry, runtime toggles for Zone 2, Zone 3, and `show_all_sources`.
- **65 Home Assistant entities across 6 platforms:**
  - **Media Player (3):** Main Zone, Zone 2, Zone 3 (power, 0.5 dB volume, mute, custom-renamed sources, sound mode).
  - **Select (21):**
    - *Controls:* Input Source (Main Zone, Zone 2, Zone 3), Sound Mode.
    - *Configuration:* Speaker Preset, Audyssey MultEQ XT32, Dirac Live Filter, Audyssey Dynamic Volume, Reference Level Offset, **Surround Level Compensation**, **Subwoofer Output (LFE / LFE + Main)**, **Low Pass Filter (LFE)**, Dialogue Enhancer, Audio Restorer, HDMI Monitor Output, HDMI Video Mode, HDMI Audio Output, Bluetooth Transmitter, Eco Mode, Display Dimmer, Auto Standby.
  - **Switch (10):** **Subwoofer** (`PSSWR ON/OFF`), Audyssey Dynamic EQ, Audyssey LFC, Cinema EQ, Loudness Management, Speaker Virtualizer, Tone Control, Dialog Level Adjust, Subwoofer Level Adjust, All Zone Stereo.
  - **Number (54 total: 27 enabled by default + 27 optional extra-layout entities):** Subwoofer 1–4 Levels, Front L/R, Center, Surround L/R, Front Dolby L/R Levels (plus optional Surround Back / Height / Top Levels), Speaker Distance sliders (`0.00–18.00 m`) for all active + optional channels, Dialog Level, Bass, Treble, Audio Delay, Audyssey LFC Containment, Main Zone / Zone 2 / Zone 3 Sleep Timers.
  - **Bundled Custom Lovelace Card (`custom:denon-x3800h-card`):** Tabbed AVR remote (Main, Sub & Audio incl. all channel levels & speaker distances, Audyssey, Video & Sys, Zones) + Visual Card Editor, auto-registered via `frontend.py`.
  - **Button (15):** Quick Select 1–4 (Main Zone, Zone 2, Zone 3), System Standby, Reset Channel Levels, Refresh State.
  - **Sensor (4):** Audio Format, Audio Sample Rate, Audio Input Channels, Telnet Connection (`connected`/`disconnected`).
- **Custom Home Assistant Services:** `denon_x3800h.send_command` and `denon_x3800h.select_quick_select`.
- **Automated Unit Tests (`tests/`):** 52 passing tests across `test_state.py`, `test_api_telnet.py` (including real loopback TCP Telnet server tests + mocked port 11080 extras & distances), and `test_integration.py` (all 6 platforms, config flow, services, unload, frontend card registration/version sync, manifest/translation parity, unique ID uniqueness).

---

## 3. Known Limitations, Potential Bugs & Half-Finished Work

1. **Unverified firmware-specific Telnet commands on physical AVC-X3800H:**
   - Unit tests validate protocol encoding/decoding against a loopback mock server, not every individual command against the live AVC-X3800H firmware.
   - Commands that vary across Denon firmware versions — specifically `SSFUN ?` / `SSSOD ?` (custom/hidden sources), `PSDIRAC`, `PSLFC`, `PSCNTAMT`, `BTTX`, `VSAUDIO`, and `SSINFAIS*` — need live verification in Home Assistant. If a command isn't supported by the firmware, its entity will remain `unknown` until set or until the exact response prefix is matched.
2. **Port `11080` Web Control extras (`Subwoofer Output`, `LPF for LFE`, `Surround Level Compensation`):**
   - Port `11080` is currently fixed to `DEFAULT_WEB_PORT = 11080` and not configurable in `config_flow.py`.
   - These 3 values are **not pushed in real time** if changed from the physical remote or Denon app; they update on Telnet reconnect, on pressing **Refresh State**, or optimistically when changed from Home Assistant.
   - The AVR's Boost.Beast web server on port `11080` can become temporarily slow or time out if queried heavily or while entering standby; reads gracefully skip on failure, while writes raise an error if port `11080` is unreachable.
3. **Single Telnet client hardware limit:**
   - Denon AVRs allow only **one active TCP port 23 connection** at a time. Any other client (built-in `denonavr`, mobile script, Crestron/Control4) connecting to port `23` will block or drop Home Assistant's session.
4. **No GitHub Releases or CI workflows yet:**
   - No `v3.1.0` Git tag / GitHub Release exists yet (HACS installs from `main`), and there are no GitHub Actions workflows for `pytest`, `hassfest`, or HACS validation.
5. **Local host directory permissions (outside repo code):**
   - `/srv/GIT/ha-denon-x3800h` is owned by `sander:sander` (`775`), while parent `/srv/GIT` is `drwxrwxrwx` (`root:root`) locally; consider tightening `/srv/GIT` to `sander:sander` (`755`) and `~/.git-credentials` to `600`.

---

## 4. Exact Next Steps

1. **Test `v3.1.0` live in Home Assistant:**
   - In HACS, add/redownload `https://github.com/sanderbrauns/ha-denon-x3800h` (category: **Integration**, `main` branch) and restart Home Assistant.
   - Add/verify **Denon AVR-X3800H** pointing to `192.168.2.193` (Telnet port `23`) with **Network → Network Control → Always On** set on the receiver (and ensure Home Assistant's built-in `denonavr` integration is not also holding Telnet port `23` open).
2. **Verify entity states & capture any unparsed Telnet lines:**
   - Check that **Input Source** shows your renamed inputs (e.g. `Living Room TV`), and test **Subwoofer Output**, **Low Pass Filter (LFE)**, and **Surround Level Compensation**.
   - If any entity stays `unknown` or fails to switch, enable debug logging in Home Assistant (`custom_components.denon_x3800h: debug`) and inspect the exact Telnet lines / responses to adjust parsers in `api.py`.
3. **Tag a GitHub release:**
   - Create a Git tag (`git tag v3.1.0 && git push origin v3.1.0`) and GitHub Release so HACS tracks versioned releases instead of `main`.
4. **Add CI validation (optional but recommended for HACS):**
   - Add `.github/workflows/ci.yml` running `pytest`, `home-assistant/actions/hassfest`, and `hacs/action`.
5. **Harden local directory permissions:**
   - Run `sudo chown sander:sander /srv/GIT && chmod 755 /srv/GIT && chmod 600 ~/.git-credentials`.
