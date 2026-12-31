# GEMINI.md — Project Context & Engineering Guide

This repository contains **`denon_x3800h`**, a HACS-compatible Home Assistant custom integration (with a bundled Lovelace card) for the **Denon AVR-X3800H / AVC-X3800H** (`v3.4.0`).

---

## 1. Tech Stack

- **Language:** Python 3.12+ (tested locally on Python 3.14.8)
- **Target Platform:** Home Assistant Core `>= 2024.6.0` (modern `ConfigEntry[Coordinator]` / `entry.runtime_data`, `EntityDescription`, `OptionsFlow`, `async_step_reconfigure`, `iot_class: local_push`)
- **Packaging:** HACS custom integration (`hacs.json`, `custom_components/denon_x3800h/manifest.json`)
- **Runtime Dependencies:** **None** (`"requirements": []` in `manifest.json`) — uses Python stdlib (`asyncio`, `dataclasses`, `re`, `xml.etree.ElementTree`, `urllib.parse`) and Home Assistant's built-in `aiohttp` client session (`async_get_clientsession`)
- **Testing:** `pytest` (using stdlib `asyncio.run(...)` — no `pytest-asyncio` required; lightweight Home Assistant/voluptuous stubs in `tests/conftest.py` allow running the full suite without Home Assistant installed)

---

## 2. Directory Structure

```text
/srv/GIT/ha-denon-x3800h/
├── GEMINI.md                                   # This file (agent context & conventions)
├── STATUS.md                                   # Current release status, known caveats, next steps
├── README.md                                   # User-facing HACS & setup documentation
├── hacs.json                                   # HACS repository metadata
├── pyproject.toml                              # Pytest configuration (testpaths = ["tests"], pythonpath = ["."])
├── custom_components/denon_x3800h/
│   ├── __init__.py                             # Entry setup/unload, reload listener, services, frontend card registration
│   ├── manifest.json                           # HA integration manifest (domain: denon_x3800h, version: 3.4.0, deps: http, frontend)
│   ├── const.py                                # Ports, config keys, Telnet CV/command/enum maps, distance index map, TELNET_INIT_QUERIES
│   ├── state.py                                # Typed state dataclasses & Denon volume/trim/tone codecs (no HA imports)
│   ├── api.py                                  # Async Telnet (port 23) push/command client + 4 targeted port 11080 helpers (no HA imports)
│   ├── coordinator.py                          # Push-only DataUpdateCoordinator[ReceiverState] (update_interval=None)
│   ├── config_flow.py                          # UI setup (TCP port 23 probe), Reconfigure flow, Options flow
│   ├── entity.py                               # Shared DenonX3800HEntity base class & DeviceInfo
│   ├── frontend.py                             # Static path + add_extra_js_url registration for bundled Lovelace card
│   ├── frontend/denon-x3800h-card.js           # Zero-dependency Web Component custom card (custom:denon-x3800h-card) + Visual Card Editor
│   ├── media_player.py                         # Main Zone, Zone 2, Zone 3 media players
│   ├── select.py                               # Input Source & Sound Mode controls + 17 audio/EQ/video/system selects (with RestoreEntity)
│   ├── switch.py                               # 10 audio/EQ switches incl. Subwoofer On/Off (with RestoreEntity)
│   ├── number.py                               # Channel trims (subs 1–4 + all speakers), speaker distances (0.00–18.00 m), tone, delay, LFC, sleep timers (with RestoreEntity)
│   ├── button.py                               # 15 buttons (Quick Select 1–4 per zone, System Standby, Reset Channel Levels, Refresh State)
│   ├── sensor.py                               # 4 diagnostic sensors (audio format, sample rate, input channels, Telnet status)
│   ├── services.yaml                           # Service schemas for Home Assistant UI
│   ├── strings.json                            # Canonical UI & entity translations
│   └── translations/en.json                    # English translations (must stay identical to strings.json)
└── tests/
    ├── conftest.py                             # Automatic HA/voluptuous stubs, MockDenonTelnetServer (real loopback TCP), MockHTTPSession
    ├── test_state.py                           # Volume, trim, tone codecs, ZoneState, ReceiverState source filtering
    ├── test_api_telnet.py                      # Telnet line parsers, live loopback TCP push/commands, 3 port 11080 extras
    └── test_integration.py                     # All 6 entity platforms, config flow, services, unload, manifest/translation checks
```

---

## 3. Exact Build / Validate / Test / Deploy Commands

There is no compilation or bundling step; Home Assistant loads `custom_components/denon_x3800h/` directly.

```bash
# 1. Bytecode syntax check across component and tests
cd /srv/GIT/ha-denon-x3800h && python3 -m compileall -q custom_components tests

# 2. Run full unit test suite (currently 52 tests, runs in <1s)
cd /srv/GIT/ha-denon-x3800h && pytest -v

# 2b. Validate bundled Lovelace card JavaScript syntax
cd /srv/GIT/ha-denon-x3800h && node --check custom_components/denon_x3800h/frontend/denon-x3800h-card.js

# 3. Validate JSON & YAML files
cd /srv/GIT/ha-denon-x3800h && python3 -c "
import json, pathlib, yaml
for p in ('hacs.json', 'custom_components/denon_x3800h/manifest.json', 'custom_components/denon_x3800h/strings.json', 'custom_components/denon_x3800h/translations/en.json'):
    json.loads(pathlib.Path(p).read_text())
yaml.safe_load(pathlib.Path('custom_components/denon_x3800h/services.yaml').read_text())
print('All JSON/YAML valid')
"

# 4. Push to GitHub (credential.helper store is configured for HTTPS origin)
cd /srv/GIT/ha-denon-x3800h && GIT_TERMINAL_PROMPT=0 git push origin main
```

---

## 4. Key Architectural Decisions

1. **Telnet-Primary (`TCP port 23`) Push Architecture (Zero Periodic HTTP Polling):**
   - Earlier iterations explored port `8080` (`/goform/AppCommand.xml`) and full port `11080` Web Control polling. On the target Denon AVC-X3800H firmware, port `8080` `AppCommand.xml` returns an empty `<rx></rx>`, and the user explicitly prefers a lightweight **Telnet-primary** integration.
   - `DenonX3800HCoordinator` sets `update_interval=None` and pushes state updates immediately via `async_set_updated_data()` whenever a `\r`-delimited Telnet frame arrives.
   - Custom renamed input labels and hidden inputs are fetched over Telnet via `SSFUN ?` and `SSSOD ?`.
   - `entity.py` ties entity availability directly to `client.telnet_connected` (except the `telnet_status` diagnostic sensor, which stays available so disconnects are visible).

2. **Targeted 4-Endpoint Port `11080` Helper (Only for Non-Telnet Settings):**
   - Four X3800H settings do **not** exist in Denon's Telnet protocol and are only available on the AVR's Boost.Beast Web Control API (`port 11080`):
     - **Speaker Distances (`0.00`–`18.00 m`, `0.01 m` step, stored in cm):** `GET/SET /ajax/speakers/{get,set}_config?type=4` (`<Distances><List><Speaker index="N">CM</Speaker></List></Distances>`) — verified against live AVC-X3800H (`index="0"` FL, `"1"` FR, `"2"` Center, `"3..6"` SW1..4, `"7"` SL, `"8"` SR, `"16"` FDL, `"17"` FDR, etc.).
     - **Subwoofer Output (`LFE` / `LFE + Main`):** `GET/SET /ajax/speakers/{get,set}_config?type=16` (`<SubwooferOutput>1|2</SubwooferOutput>`)
     - **Low Pass Filter (LFE) (`70`–`250 Hz`):** `GET/SET /ajax/speakers/{get,set}_config?type=17` (`<LPFforLFE>70..250</LPFforLFE>`)
     - **Surround Level Compensation (`Heavy`/`Medium`/`Light`/`Off`):** `GET/SET /ajax/audio/{get,set}_config?type=9` (`<SurroundLevelCompensation>1|2|3|4</SurroundLevelCompensation>`)
   - These endpoints are queried **only** inside `async_refresh()` (on Telnet connect, on AVR power-on transition, and when pressing **Refresh State**) and written on demand. Failures are silently skipped on read so they never degrade Telnet availability, and `select.py`, `switch.py`, and `number.py` use `RestoreEntity` so values survive restarts.

2b. **Bundled Lovelace Card (`custom:denon-x3800h-card`):**
   - `frontend.py` registers `/denon_x3800h_static/denon-x3800h-card.js` and calls `add_extra_js_url(..., ?v=<CARD_VERSION>)` once per HA instance.
   - Whenever bumping `manifest.json["version"]`, also update `CARD_VERSION` in `frontend.py`, `CARD_VERSION` in `frontend/denon-x3800h-card.js`, and the version assertion in `tests/test_integration.py` (enforced automatically by `test_frontend_card_registration_and_version_sync`).

3. **Dedicated Control Selects on the Device Page:**
   - Home Assistant hides `media_player` source selection inside the More-Info modal (and hides it completely when `off`/`unknown`). To keep source and sound mode directly accessible on the Device page and dashboards, `select.py` exposes `input_source`, `zone_2_input_source`, `zone_3_input_source`, and `sound_mode` with `entity_category = None` (Controls).

4. **Protocol Layer Decoupled from Home Assistant:**
   - `const.py`, `state.py`, and `api.py` contain **zero `homeassistant` imports**, keeping protocol logic cleanly unit-testable and reusable.

5. **Optimistic Local State Updates:**
   - High-level `async_set_*` methods update `self.state` and notify callbacks immediately after sending the command so Home Assistant UI reflects changes without latency, while incoming Telnet echoes remain authoritative.

---

## 5. Important Constraints & Gotchas

- **Single Telnet Client Hardware Limit:** Denon AVRs allow only **one** simultaneous TCP connection on port `23`. Do **not** casually open a live Telnet connection to the user's receiver from CLI tools while Home Assistant is running, or you may drop HA's session.
- **Boost.Beast (`port 11080`) Stability:** Never probe unverified `type=` query parameters or send rapid concurrent HTTP requests to port `11080` — the AVR's embedded Boost.Beast server can stall/time out. Always serialize requests through `self._web_lock` and only call verified endpoint/type pairs.
- **Denon Telnet Wire Format Details:**
  - All commands are case-sensitive ASCII terminated by `\r` (`0x0D`), never `\n`, with `60 ms` minimum spacing enforced via `self._send_lock`.
  - **Volume (`MV`):** 2 digits = integer (`MV45` → `45.0`), 3 digits = half-step (`MV455` → `45.5`); `80` = `0.0 dB`. Always parse `MVMAX` before `MV\d{2,3}`. Zone 2/3 (`Z2`/`Z3`) use 2-digit integers only.
  - **Channel/Dialog Trims (`CVSW`–`CVSW4`, `CVC`, `PSDIL`):** `50` = `0.0 dB`, `38` = `-12.0 dB`, `62` = `+12.0 dB`; 3-digit `505` = `+0.5 dB`, `495` = `-0.5 dB`.
  - **Tone (`PSBAS`, `PSTRE`):** `44` = `-6 dB`, `50` = `0 dB`, `56` = `+6 dB`.
  - **Sound Mode vs. Quick Select:** Ignore `MSQUICK*` when parsing `MS*` lines so pressing Quick Select doesn't overwrite `sound_mode`. Ignore `SSFUNEND` / `SSSODEND` sentinel lines.
- **Backward Compatibility for Existing Config Entries:** Earlier versions stored `http_port`, `use_https`, `use_telnet`, and `scan_interval` in config entries. `__init__.py` intentionally ignores unknown legacy keys so existing HA entries upgrade cleanly without re-adding.
- **Test Stub Environment:** Neither `homeassistant` nor `aiohttp` is installed on this host. `tests/conftest.py` installs stubs at import time whenever `homeassistant` is missing. If you add new HA imports (e.g. a new helper or entity base), update `tests/conftest.py` accordingly so `pytest` stays green offline.
- **Strict Translation & Version Checks in Tests:**
  - `tests/test_integration.py` asserts `strings.json == translations/en.json`, verifies every entity `translation_key` and every `select` option state exists in `strings.json`, verifies all `unique_id` values are globally unique, and checks `manifest.json["version"]`.
  - Whenever bumping `manifest.json` version, update the matching version assertion in `tests/test_integration.py`.
- **No Hardcoded IPs or Credentials:** Never commit receiver IPs inside `custom_components/` or read/commit `~/.git-credentials` or SSH keys.
- **Git Workspace Note:** The local checkout lives at `/srv/GIT/ha-denon-x3800h` (owned by `sander:sander`, `drwxrwxr-x`), inside `/srv/GIT` (`root:root`, `drwxrwxrwx`).
