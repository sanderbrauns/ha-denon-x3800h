/**
 * Denon AVR/AVC-X3800H Custom Lovelace Card & Visual Editor
 * Bundled with the ha-denon-x3800h Home Assistant integration.
 */

const CARD_VERSION = "3.4.0";
const CARD_TAG = "denon-x3800h-card";
const EDITOR_TAG = "denon-x3800h-card-editor";

const SPEAKER_LEVEL_SPECS = [
  ["front_left_level", "Front Left"],
  ["front_right_level", "Front Right"],
  ["center_channel_level", "Center"],
  ["surround_left_level", "Surround Left"],
  ["surround_right_level", "Surround Right"],
  ["front_dolby_left_level", "Front Dolby Left"],
  ["front_dolby_right_level", "Front Dolby Right"],
  ["surround_back_left_level", "Surround Back Left"],
  ["surround_back_right_level", "Surround Back Right"],
  ["front_height_left_level", "Front Height Left"],
  ["front_height_right_level", "Front Height Right"],
  ["top_front_left_level", "Top Front Left"],
  ["top_front_right_level", "Top Front Right"],
  ["top_middle_left_level", "Top Middle Left"],
  ["top_middle_right_level", "Top Middle Right"],
  ["top_rear_left_level", "Top Rear Left"],
  ["top_rear_right_level", "Top Rear Right"],
  ["rear_height_left_level", "Rear Height Left"],
  ["rear_height_right_level", "Rear Height Right"],
];

const SPEAKER_DISTANCE_SPECS = [
  ["front_left_distance", "Front Left"],
  ["front_right_distance", "Front Right"],
  ["center_distance", "Center"],
  ["surround_left_distance", "Surround Left"],
  ["surround_right_distance", "Surround Right"],
  ["front_dolby_left_distance", "Front Dolby Left"],
  ["front_dolby_right_distance", "Front Dolby Right"],
  ["surround_back_left_distance", "Surround Back Left"],
  ["surround_back_right_distance", "Surround Back Right"],
  ["front_height_left_distance", "Front Height Left"],
  ["front_height_right_distance", "Front Height Right"],
  ["top_front_left_distance", "Top Front Left"],
  ["top_front_right_distance", "Top Front Right"],
  ["top_middle_left_distance", "Top Middle Left"],
  ["top_middle_right_distance", "Top Middle Right"],
  ["top_rear_left_distance", "Top Rear Left"],
  ["top_rear_right_distance", "Top Rear Right"],
  ["rear_height_left_distance", "Rear Height Left"],
  ["rear_height_right_distance", "Rear Height Right"],
];

const OPTION_LABELS = {
  // Speaker Preset
  preset_1: "Preset 1",
  preset_2: "Preset 2",
  // Audyssey MultEQ XT32
  reference: "Reference",
  lr_bypass: "L/R Bypass",
  flat: "Flat",
  // Dirac Live
  slot_1: "Slot 1",
  slot_2: "Slot 2",
  slot_3: "Slot 3",
  // Dynamic Volume / Dialogue / Restorer / SLC
  off: "Off",
  on: "On",
  auto: "Auto",
  light: "Light",
  low: "Low",
  medium: "Medium",
  high: "High",
  heavy: "Heavy",
  // Reference Level Offset
  "0_db": "0 dB",
  "5_db": "5 dB",
  "10_db": "10 dB",
  "15_db": "15 dB",
  // Subwoofer Output
  lfe: "LFE",
  lfe_main: "LFE + Main",
  // LPF for LFE
  "70_hz": "70 Hz",
  "80_hz": "80 Hz",
  "90_hz": "90 Hz",
  "100_hz": "100 Hz",
  "110_hz": "110 Hz",
  "120_hz": "120 Hz",
  "150_hz": "150 Hz",
  "180_hz": "180 Hz",
  "200_hz": "200 Hz",
  "250_hz": "250 Hz",
  // HDMI & Video
  monitor_1: "Monitor 1",
  monitor_2: "Monitor 2",
  game: "Game",
  movie: "Movie",
  bypass: "Bypass",
  avr: "AVR",
  tv: "TV",
  // Bluetooth Transmitter
  bluetooth_and_speakers: "Bluetooth + Speakers",
  bluetooth_only: "Bluetooth Only",
  // Dimmer
  bright: "Bright",
  dim: "Dim",
  dark: "Dark",
  // Auto Standby
  "15_min": "15 minutes",
  "30_min": "30 minutes",
  "60_min": "60 minutes",
};

const DEFAULT_CONFIG = {
  entity: "",
  name: "",
  default_tab: "main",
  subwoofers: 1,
  show_signal_badge: true,
  show_quick_sub: true,
  show_distances: true,
  show_audio_tab: true,
  show_audyssey_tab: true,
  show_device_tab: true,
  show_zones_tab: true,
};

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatOptionLabel(opt, selectKey = "") {
  if (selectKey === "hdmi_monitor_output" && opt === "auto") {
    return "Auto (Dual)";
  }
  if (Object.prototype.hasOwnProperty.call(OPTION_LABELS, opt)) {
    return OPTION_LABELS[opt];
  }
  return String(opt);
}

function formatDb(val) {
  const num = Number(val);
  if (!Number.isFinite(num)) return "--";
  const sign = num > 0 ? "+" : "";
  return `${sign}${num.toFixed(1)} dB`;
}

function formatNumberVal(val, unit) {
  const num = Number(val);
  if (!Number.isFinite(num)) return "--";
  if (unit === "dB") return formatDb(num);
  if (unit === "m") return `${num.toFixed(2)} m`;
  return unit ? `${num} ${unit}` : `${num}`;
}

function findMainZoneEntities(hass) {
  if (!hass || !hass.states) return [];
  const results = [];
  const entitiesReg = hass.entities || {};
  for (const eid of Object.keys(hass.states)) {
    if (!eid.startsWith("media_player.")) continue;
    const reg = entitiesReg[eid];
    const st = hass.states[eid];
    const isDenonPlatform = reg && reg.platform === "denon_x3800h";
    const looksLikeMain =
      eid.endsWith("_main_zone") &&
      st &&
      st.attributes &&
      ("max_volume_raw" in st.attributes || "speaker_preset" in st.attributes || st.attributes.zone === 1);
    if ((isDenonPlatform && (eid.endsWith("_main_zone") || st?.attributes?.zone === 1)) || looksLikeMain) {
      results.push(eid);
    }
  }
  return results.sort();
}

const CARD_STYLES = `
  :host {
    display: block;
    --dx-accent: var(--primary-color, #03a9f4);
    --dx-bg-subtle: var(--secondary-background-color, rgba(127, 127, 127, 0.1));
    --dx-border: var(--divider-color, rgba(127, 127, 127, 0.2));
    --dx-text: var(--primary-text-color, #e1e1e1);
    --dx-text-sec: var(--secondary-text-color, #9b9b9b);
    --dx-ok: var(--success-color, #4caf50);
    --dx-err: var(--error-color, #f44336);
    --dx-warn: var(--warning-color, #ff9800);
    --dx-radius: 12px;
  }

  ha-card {
    overflow: hidden;
    color: var(--dx-text);
  }

  .card-wrap {
    padding: 14px 16px 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  /* Header */
  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }

  .title-block {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }

  .avr-icon {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: var(--dx-bg-subtle);
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--dx-text-sec);
    flex-shrink: 0;
    transition: background 0.2s, color 0.2s;
  }

  .avr-icon.on {
    background: color-mix(in srgb, var(--dx-accent) 18%, transparent);
    color: var(--dx-accent);
  }

  .title-meta {
    min-width: 0;
  }

  .title-row {
    display: flex;
    align-items: center;
    gap: 7px;
  }

  .title {
    font-size: 16px;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .conn-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
    background: var(--dx-text-sec);
    cursor: pointer;
  }
  .conn-dot.connected { background: var(--dx-ok); box-shadow: 0 0 6px var(--dx-ok); }
  .conn-dot.disconnected { background: var(--dx-err); box-shadow: 0 0 6px var(--dx-err); }

  .subtitle {
    font-size: 12px;
    color: var(--dx-text-sec);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-top: 1px;
  }

  .power-btn {
    width: 40px;
    height: 40px;
    border-radius: 50%;
    border: 1px solid var(--dx-border);
    background: var(--dx-bg-subtle);
    color: var(--dx-text-sec);
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    flex-shrink: 0;
    transition: all 0.18s ease;
  }

  .power-btn.on {
    background: var(--dx-accent);
    border-color: var(--dx-accent);
    color: #fff;
  }

  .power-btn:hover {
    filter: brightness(1.1);
  }

  /* Signal Badge Strip */
  .signal-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11px;
    font-weight: 500;
    padding: 3px 8px;
    border-radius: 999px;
    background: var(--dx-bg-subtle);
    border: 1px solid var(--dx-border);
    color: var(--dx-text-sec);
    letter-spacing: 0.01em;
  }

  .pill.active {
    color: var(--dx-accent);
    border-color: color-mix(in srgb, var(--dx-accent) 40%, transparent);
    background: color-mix(in srgb, var(--dx-accent) 12%, transparent);
  }

  .pill ha-icon {
    --mdc-icon-size: 13px;
  }

  /* Tab Bar */
  .tabs {
    display: flex;
    gap: 4px;
    background: var(--dx-bg-subtle);
    padding: 4px;
    border-radius: 10px;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .tabs::-webkit-scrollbar { display: none; }

  .tab-btn {
    flex: 1 1 auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    border: none;
    background: transparent;
    color: var(--dx-text-sec);
    font-family: inherit;
    font-size: 12px;
    font-weight: 500;
    padding: 7px 10px;
    border-radius: 7px;
    cursor: pointer;
    white-space: nowrap;
    transition: background 0.15s, color 0.15s;
  }

  .tab-btn ha-icon {
    --mdc-icon-size: 15px;
  }

  .tab-btn.active {
    background: var(--ha-card-background, var(--card-background-color, #1c1c1c));
    color: var(--dx-accent);
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.22);
  }

  /* Sections */
  .panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .section {
    background: var(--dx-bg-subtle);
    border: 1px solid var(--dx-border);
    border-radius: var(--dx-radius);
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .section-title {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--dx-text-sec);
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .section-title ha-icon {
    --mdc-icon-size: 14px;
    color: var(--dx-accent);
  }

  /* Volume Control */
  .vol-header {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px;
  }

  .vol-readout {
    font-size: 22px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
  }

  .vol-readout.muted {
    color: var(--dx-err);
  }

  .vol-sub {
    font-size: 12px;
    color: var(--dx-text-sec);
    font-variant-numeric: tabular-nums;
  }

  .vol-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .icon-btn {
    width: 34px;
    height: 34px;
    border-radius: 8px;
    border: 1px solid var(--dx-border);
    background: var(--ha-card-background, var(--card-background-color, transparent));
    color: var(--dx-text);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    flex-shrink: 0;
    transition: all 0.15s;
  }

  .icon-btn:hover {
    border-color: var(--dx-accent);
    color: var(--dx-accent);
  }

  .icon-btn.active {
    background: var(--dx-err);
    border-color: var(--dx-err);
    color: #fff;
  }

  .icon-btn ha-icon {
    --mdc-icon-size: 18px;
  }

  /* Sliders */
  input[type="range"] {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: var(--dx-border);
    outline: none;
    cursor: pointer;
    accent-color: var(--dx-accent);
  }

  input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: var(--dx-accent);
    border: 2px solid var(--ha-card-background, #fff);
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
    cursor: pointer;
  }

  input[type="range"]::-moz-range-thumb {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: var(--dx-accent);
    border: 2px solid var(--ha-card-background, #fff);
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
    cursor: pointer;
  }

  .slider-row {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }

  .slider-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 13px;
  }

  .slider-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: var(--dx-text);
  }

  .slider-label ha-icon {
    --mdc-icon-size: 16px;
    color: var(--dx-text-sec);
  }

  .slider-val {
    font-weight: 600;
    font-size: 12px;
    color: var(--dx-accent);
    font-variant-numeric: tabular-nums;
  }

  /* Form Grid / Selects */
  .grid-2 {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }

  @media (max-width: 420px) {
    .grid-2 {
      grid-template-columns: 1fr;
    }
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .field label {
    font-size: 11px;
    font-weight: 500;
    color: var(--dx-text-sec);
    display: flex;
    align-items: center;
    gap: 4px;
  }

  .field label ha-icon {
    --mdc-icon-size: 14px;
  }

  select {
    width: 100%;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid var(--dx-border);
    background: var(--ha-card-background, var(--card-background-color, #1c1c1c));
    color: var(--dx-text);
    font-family: inherit;
    font-size: 13px;
    cursor: pointer;
    outline: none;
  }

  select:focus {
    border-color: var(--dx-accent);
  }

  /* Quick Select Buttons */
  .qs-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6px;
  }

  .qs-btn {
    padding: 8px 4px;
    border-radius: 8px;
    border: 1px solid var(--dx-border);
    background: var(--ha-card-background, var(--card-background-color, transparent));
    color: var(--dx-text);
    font-family: inherit;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s;
  }

  .qs-btn:hover {
    border-color: var(--dx-accent);
    color: var(--dx-accent);
  }

  .qs-btn:active {
    transform: scale(0.97);
    background: color-mix(in srgb, var(--dx-accent) 18%, transparent);
  }

  /* Switch Rows & Toggle Chips */
  .toggle-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .toggle-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    min-height: 30px;
  }

  .toggle-info {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    min-width: 0;
  }

  .toggle-info ha-icon {
    --mdc-icon-size: 18px;
    color: var(--dx-text-sec);
    flex-shrink: 0;
  }

  .toggle-info.on ha-icon {
    color: var(--dx-accent);
  }

  .switch {
    position: relative;
    width: 42px;
    height: 24px;
    border-radius: 999px;
    border: 1px solid var(--dx-border);
    background: var(--dx-border);
    cursor: pointer;
    flex-shrink: 0;
    transition: background 0.18s, border-color 0.18s;
    padding: 0;
  }

  .switch::after {
    content: "";
    position: absolute;
    top: 2px;
    left: 2px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #fff;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
    transition: transform 0.18s;
  }

  .switch.on {
    background: var(--dx-accent);
    border-color: var(--dx-accent);
  }

  .switch.on::after {
    transform: translateX(18px);
  }

  .switch.unknown {
    opacity: 0.65;
  }

  /* Segmented Control */
  .seg-group {
    display: flex;
    gap: 4px;
    background: var(--ha-card-background, var(--card-background-color, transparent));
    border: 1px solid var(--dx-border);
    border-radius: 8px;
    padding: 3px;
  }

  .seg-btn {
    flex: 1;
    border: none;
    background: transparent;
    color: var(--dx-text-sec);
    font-family: inherit;
    font-size: 12px;
    font-weight: 600;
    padding: 6px 8px;
    border-radius: 6px;
    cursor: pointer;
    transition: all 0.15s;
  }

  .seg-btn.active {
    background: var(--dx-accent);
    color: #fff;
  }

  /* Action Buttons */
  .action-row {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }

  .action-btn {
    flex: 1 1 130px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 9px 12px;
    border-radius: 8px;
    border: 1px solid var(--dx-border);
    background: var(--ha-card-background, var(--card-background-color, transparent));
    color: var(--dx-text);
    font-family: inherit;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s;
  }

  .action-btn:hover {
    border-color: var(--dx-accent);
    color: var(--dx-accent);
  }

  .action-btn.danger {
    color: var(--dx-err);
    border-color: color-mix(in srgb, var(--dx-err) 45%, transparent);
  }

  .action-btn.danger.confirming {
    background: var(--dx-err);
    color: #fff;
    border-color: var(--dx-err);
  }

  .action-btn ha-icon {
    --mdc-icon-size: 16px;
  }

  /* Zone Header */
  .zone-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .zone-title {
    font-size: 14px;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .empty-state {
    padding: 20px;
    text-align: center;
    color: var(--dx-text-sec);
    font-size: 13px;
  }
`;

class DenonX3800HCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { ...DEFAULT_CONFIG };
    this._hass = null;
    this._activeTab = "main";
    this._lastSig = "";
    this._draggingEntity = null;
    this._confirming = new Map();
    this._entityCache = null;
    this._entityCacheMain = null;
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TAG);
  }

  static getStubConfig(hass) {
    const mains = findMainZoneEntities(hass);
    return {
      ...DEFAULT_CONFIG,
      entity: mains[0] || "",
    };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Invalid configuration");
    }
    this._config = {
      ...DEFAULT_CONFIG,
      ...config,
      subwoofers: Math.max(1, Math.min(4, Number(config.subwoofers ?? 1) || 1)),
    };
    this._activeTab = this._config.default_tab || "main";
    this._entityCache = null;
    this._lastSig = "";
    if (this._hass) {
      this._renderIfNeeded(true);
    }
  }

  set hass(hass) {
    this._hass = hass;
    if (this._draggingEntity) {
      return;
    }
    if (this.shadowRoot && this.shadowRoot.activeElement?.tagName === "SELECT") {
      return;
    }
    this._renderIfNeeded(false);
  }

  getCardSize() {
    return 6;
  }

  _resolveEntities() {
    const hass = this._hass;
    if (!hass || !hass.states) return null;

    let mainEntity = this._config.entity;
    if (!mainEntity || !hass.states[mainEntity]) {
      const candidates = findMainZoneEntities(hass);
      mainEntity = candidates[0] || mainEntity;
    }
    if (!mainEntity || !hass.states[mainEntity]) {
      return null;
    }

    if (this._entityCache && this._entityCacheMain === mainEntity) {
      return this._entityCache;
    }

    const reg = hass.entities || {};
    const deviceId = reg[mainEntity]?.device_id || null;
    const deviceEntities = deviceId
      ? Object.keys(reg).filter((eid) => reg[eid]?.device_id === deviceId)
      : [];

    let prefix = mainEntity.startsWith("media_player.")
      ? mainEntity.slice("media_player.".length)
      : mainEntity;
    if (prefix.endsWith("_main_zone")) {
      prefix = prefix.slice(0, -"_main_zone".length);
    }

    const find = (domain, suffix) => {
      const exact = `${domain}.${prefix}_${suffix}`;
      if (hass.states[exact]) return exact;
      const matched = deviceEntities.find(
        (eid) => eid.startsWith(`${domain}.`) && eid.endsWith(`_${suffix}`) && hass.states[eid]
      );
      return matched || null;
    };

    const map = {
      prefix,
      deviceId,
      main_zone: mainEntity,
      zone_2: find("media_player", "zone_2"),
      zone_3: find("media_player", "zone_3"),
      // Switches
      subwoofer: find("switch", "subwoofer"),
      subwoofer_level_adjust: find("switch", "subwoofer_level_adjust"),
      audyssey_dynamic_eq: find("switch", "audyssey_dynamic_eq"),
      audyssey_lfc: find("switch", "audyssey_lfc"),
      cinema_eq: find("switch", "cinema_eq"),
      loudness_management: find("switch", "loudness_management"),
      speaker_virtualizer: find("switch", "speaker_virtualizer"),
      tone_control: find("switch", "tone_control"),
      dialog_level_adjust: find("switch", "dialog_level_adjust"),
      all_zone_stereo: find("switch", "all_zone_stereo"),
      // Selects
      input_source: find("select", "input_source"),
      zone_2_input_source: find("select", "zone_2_input_source"),
      zone_3_input_source: find("select", "zone_3_input_source"),
      sound_mode: find("select", "sound_mode"),
      speaker_preset: find("select", "speaker_preset"),
      audyssey_multeq_xt32: find("select", "audyssey_multeq_xt32"),
      dirac_live_filter: find("select", "dirac_live_filter"),
      audyssey_dynamic_volume: find("select", "audyssey_dynamic_volume"),
      reference_level_offset: find("select", "reference_level_offset"),
      surround_level_compensation: find("select", "surround_level_compensation"),
      subwoofer_output: find("select", "subwoofer_output"),
      low_pass_filter_lfe: find("select", "low_pass_filter_lfe"),
      dialogue_enhancer: find("select", "dialogue_enhancer"),
      audio_restorer: find("select", "audio_restorer"),
      hdmi_monitor_output: find("select", "hdmi_monitor_output"),
      hdmi_video_mode: find("select", "hdmi_video_mode"),
      hdmi_audio_output: find("select", "hdmi_audio_output"),
      bluetooth_transmitter: find("select", "bluetooth_transmitter"),
      eco_mode: find("select", "eco_mode"),
      display_dimmer: find("select", "display_dimmer"),
      auto_standby: find("select", "auto_standby"),
      // Numbers
      subwoofer_1_level: find("number", "subwoofer_1_level"),
      subwoofer_2_level: find("number", "subwoofer_2_level"),
      subwoofer_3_level: find("number", "subwoofer_3_level"),
      subwoofer_4_level: find("number", "subwoofer_4_level"),
      subwoofer_1_distance: find("number", "subwoofer_1_distance"),
      subwoofer_2_distance: find("number", "subwoofer_2_distance"),
      subwoofer_3_distance: find("number", "subwoofer_3_distance"),
      subwoofer_4_distance: find("number", "subwoofer_4_distance"),
      ...Object.fromEntries(SPEAKER_LEVEL_SPECS.map(([key]) => [key, find("number", key)])),
      ...Object.fromEntries(SPEAKER_DISTANCE_SPECS.map(([key]) => [key, find("number", key)])),
      dialog_level: find("number", "dialog_level"),
      bass: find("number", "bass"),
      treble: find("number", "treble"),
      audio_delay: find("number", "audio_delay"),
      audyssey_lfc_containment: find("number", "audyssey_lfc_containment"),
      main_zone_sleep_timer: find("number", "main_zone_sleep_timer"),
      zone_2_sleep_timer: find("number", "zone_2_sleep_timer"),
      zone_3_sleep_timer: find("number", "zone_3_sleep_timer"),
      // Buttons
      quick_select_1: find("button", "quick_select_1"),
      quick_select_2: find("button", "quick_select_2"),
      quick_select_3: find("button", "quick_select_3"),
      quick_select_4: find("button", "quick_select_4"),
      zone_2_quick_select_1: find("button", "zone_2_quick_select_1"),
      zone_2_quick_select_2: find("button", "zone_2_quick_select_2"),
      zone_2_quick_select_3: find("button", "zone_2_quick_select_3"),
      zone_2_quick_select_4: find("button", "zone_2_quick_select_4"),
      zone_3_quick_select_1: find("button", "zone_3_quick_select_1"),
      zone_3_quick_select_2: find("button", "zone_3_quick_select_2"),
      zone_3_quick_select_3: find("button", "zone_3_quick_select_3"),
      zone_3_quick_select_4: find("button", "zone_3_quick_select_4"),
      system_standby: find("button", "system_standby"),
      reset_channel_levels: find("button", "reset_channel_levels"),
      refresh_state: find("button", "refresh_state"),
      // Sensors
      audio_format: find("sensor", "audio_format"),
      audio_sample_rate: find("sensor", "audio_sample_rate"),
      audio_input_channels: find("sensor", "audio_input_channels"),
      telnet_connection: find("sensor", "telnet_connection"),
    };

    this._entityCache = map;
    this._entityCacheMain = mainEntity;
    return map;
  }

  _getVisibleTabs(entities) {
    const tabs = [{ id: "main", label: "Main", icon: "mdi:audio-video" }];
    if (this._config.show_audio_tab) {
      tabs.push({ id: "audio", label: "Sub & Audio", icon: "mdi:speaker" });
    }
    if (this._config.show_audyssey_tab) {
      tabs.push({ id: "audyssey", label: "Audyssey", icon: "mdi:sine-wave" });
    }
    if (this._config.show_device_tab) {
      tabs.push({ id: "device", label: "Video & Sys", icon: "mdi:cog-outline" });
    }
    if (this._config.show_zones_tab && (entities?.zone_2 || entities?.zone_3)) {
      tabs.push({ id: "zones", label: "Zones", icon: "mdi:speaker-multiple" });
    }
    return tabs;
  }

  _stateObj(eid) {
    return eid && this._hass?.states ? this._hass.states[eid] || null : null;
  }

  _computeSignature(entities) {
    if (!entities) return "none";
    const parts = [this._activeTab, JSON.stringify([...this._confirming.keys()])];
    for (const [k, eid] of Object.entries(entities)) {
      if (k === "prefix" || k === "deviceId" || !eid) continue;
      const st = this._stateObj(eid);
      if (!st) continue;
      if (k === "main_zone" || k === "zone_2" || k === "zone_3") {
        const a = st.attributes || {};
        parts.push(
          `${k}:${st.state}:${a.volume_raw}:${a.max_volume_raw}:${a.is_volume_muted}:${a.source}:${a.sound_mode}:${a.speaker_preset}`
        );
      } else if (eid.startsWith("select.")) {
        parts.push(`${k}:${st.state}:${(st.attributes?.options || []).length}`);
      } else {
        parts.push(`${k}:${st.state}`);
      }
    }
    return parts.join("|");
  }

  _renderIfNeeded(force) {
    const entities = this._resolveEntities();
    const sig = this._computeSignature(entities);
    if (!force && sig === this._lastSig) return;
    this._lastSig = sig;
    this._render(entities);
  }

  _callService(domain, service, data) {
    if (!this._hass) return;
    this._hass.callService(domain, service, data);
  }

  _fireMoreInfo(entityId) {
    if (!entityId) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        bubbles: true,
        composed: true,
        detail: { entityId },
      })
    );
  }

  _renderSelect(eid, label, icon, selectKey = "") {
    const st = this._stateObj(eid);
    if (!st) return "";
    const options = st.attributes?.options || [];
    const current = st.state;
    const isUnknown = !options.includes(current);
    const optsHtml = [
      isUnknown ? `<option value="" selected disabled>-- Select --</option>` : "",
      ...options.map((opt) => {
        const selected = opt === current ? "selected" : "";
        return `<option value="${escapeHtml(opt)}" ${selected}>${escapeHtml(
          formatOptionLabel(opt, selectKey)
        )}</option>`;
      }),
    ].join("");
    return `
      <div class="field">
        <label><ha-icon icon="${icon}"></ha-icon>${escapeHtml(label)}</label>
        <select data-select-entity="${escapeHtml(eid)}">${optsHtml}</select>
      </div>
    `;
  }

  _renderSwitchRow(eid, label, icon) {
    const st = this._stateObj(eid);
    if (!st) return "";
    const isOn = st.state === "on";
    const isUnknown = st.state !== "on" && st.state !== "off";
    return `
      <div class="toggle-row">
        <span class="toggle-info ${isOn ? "on" : ""}">
          <ha-icon icon="${icon}"></ha-icon>
          <span>${escapeHtml(label)}</span>
        </span>
        <button
          type="button"
          class="switch ${isOn ? "on" : ""} ${isUnknown ? "unknown" : ""}"
          role="switch"
          aria-checked="${isOn ? "true" : "false"}"
          aria-label="${escapeHtml(label)}"
          data-switch-entity="${escapeHtml(eid)}"
        ></button>
      </div>
    `;
  }

  _renderNumberSlider(eid, label, icon, fallbackUnit = "") {
    const st = this._stateObj(eid);
    if (!st) return "";
    const min = Number(st.attributes?.min ?? -12);
    const max = Number(st.attributes?.max ?? 12);
    const step = Number(st.attributes?.step ?? 0.5);
    const unit = st.attributes?.unit_of_measurement ?? fallbackUnit;
    const numVal = Number(st.state);
    const hasVal = Number.isFinite(numVal);
    const sliderVal = hasVal ? numVal : Math.max(min, Math.min(max, 0));
    const displayVal = hasVal ? formatNumberVal(numVal, unit) : "--";
    return `
      <div class="slider-row">
        <div class="slider-top">
          <span class="slider-label"><ha-icon icon="${icon}"></ha-icon>${escapeHtml(label)}</span>
          <span class="slider-val" data-slider-val="${escapeHtml(eid)}">${escapeHtml(displayVal)}</span>
        </div>
        <input
          type="range"
          min="${min}"
          max="${max}"
          step="${step}"
          value="${sliderVal}"
          data-number-entity="${escapeHtml(eid)}"
          data-number-unit="${escapeHtml(unit)}"
        />
      </div>
    `;
  }

  _renderVolumeBlock(mpEid, title = "") {
    const st = this._stateObj(mpEid);
    if (!st) return "";
    const a = st.attributes || {};
    const maxRaw = Number(a.max_volume_raw ?? 98);
    const raw = Number.isFinite(Number(a.volume_raw))
      ? Number(a.volume_raw)
      : Number.isFinite(Number(a.volume_level))
      ? Math.round(Number(a.volume_level) * maxRaw * 2) / 2
      : 0;
    const db = Number.isFinite(Number(a.volume_db)) ? Number(a.volume_db) : raw - 80;
    const muted = Boolean(a.is_volume_muted);
    const step = a.zone && a.zone > 1 ? 1 : 0.5;
    const readout = muted ? "MUTED" : formatDb(db);
    return `
      <div class="vol-header">
        <div>
          ${title ? `<div class="section-title">${escapeHtml(title)}</div>` : ""}
          <span class="vol-readout ${muted ? "muted" : ""}" data-vol-readout="${escapeHtml(mpEid)}">${escapeHtml(
      readout
    )}</span>
        </div>
        <span class="vol-sub" data-vol-raw="${escapeHtml(mpEid)}">${raw.toFixed(step < 1 ? 1 : 0)} / ${maxRaw.toFixed(
      0
    )}</span>
      </div>
      <div class="vol-row">
        <button type="button" class="icon-btn ${muted ? "active" : ""}" data-mute-entity="${escapeHtml(
      mpEid
    )}" title="Mute">
          <ha-icon icon="${muted ? "mdi:volume-off" : "mdi:volume-high"}"></ha-icon>
        </button>
        <button type="button" class="icon-btn" data-vol-step="-1" data-vol-entity="${escapeHtml(
          mpEid
        )}" title="Volume Down">
          <ha-icon icon="mdi:minus"></ha-icon>
        </button>
        <input
          type="range"
          min="0"
          max="${maxRaw}"
          step="${step}"
          value="${raw}"
          data-vol-slider="${escapeHtml(mpEid)}"
          data-vol-max="${maxRaw}"
        />
        <button type="button" class="icon-btn" data-vol-step="1" data-vol-entity="${escapeHtml(
          mpEid
        )}" title="Volume Up">
          <ha-icon icon="mdi:plus"></ha-icon>
        </button>
      </div>
    `;
  }

  _renderMainTab(e) {
    const qsBtns = [1, 2, 3, 4]
      .map((slot) => {
        const bid = e[`quick_select_${slot}`];
        if (!bid) return "";
        return `<button type="button" class="qs-btn" data-button-entity="${escapeHtml(bid)}">QS ${slot}</button>`;
      })
      .join("");

    const quickSubHtml =
      this._config.show_quick_sub && (e.subwoofer || e.subwoofer_1_level)
        ? `
          <div class="section">
            <div class="section-title"><ha-icon icon="mdi:speaker"></ha-icon>Subwoofer Quick Control</div>
            ${this._renderSwitchRow(e.subwoofer, "Subwoofer", "mdi:speaker")}
            ${this._renderNumberSlider(e.subwoofer_1_level, "Subwoofer 1 Level", "mdi:tune", "dB")}
          </div>
        `
        : "";

    return `
      <div class="panel">
        <div class="section">
          ${this._renderVolumeBlock(e.main_zone, "Master Volume")}
        </div>
        <div class="section">
          <div class="grid-2">
            ${this._renderSelect(e.input_source, "Input Source", "mdi:import")}
            ${this._renderSelect(e.sound_mode, "Sound Mode", "mdi:surround-sound")}
          </div>
          ${
            qsBtns
              ? `
            <div class="section-title" style="margin-top:4px;"><ha-icon icon="mdi:lightning-bolt"></ha-icon>Quick Select</div>
            <div class="qs-grid">${qsBtns}</div>
          `
              : ""
          }
        </div>
        ${quickSubHtml}
      </div>
    `;
  }

  _renderAudioTab(e) {
    const subSliders = [];
    for (let i = 1; i <= this._config.subwoofers; i++) {
      const sid = e[`subwoofer_${i}_level`];
      if (sid) {
        subSliders.push(this._renderNumberSlider(sid, `Subwoofer ${i} Level`, "mdi:speaker", "dB"));
      }
    }

    const channelLevelSliders = SPEAKER_LEVEL_SPECS.map(([key, label]) =>
      e[key] ? this._renderNumberSlider(e[key], label, "mdi:speaker", "dB") : ""
    ).join("");

    const distanceSliders = [];
    if (this._config.show_distances) {
      for (const [key, label] of SPEAKER_DISTANCE_SPECS) {
        if (e[key]) {
          distanceSliders.push(this._renderNumberSlider(e[key], label, "mdi:ruler", "m"));
        }
      }
      for (let i = 1; i <= this._config.subwoofers; i++) {
        const did = e[`subwoofer_${i}_distance`];
        if (did) {
          distanceSliders.push(
            this._renderNumberSlider(did, `Subwoofer ${i}`, "mdi:ruler", "m")
          );
        }
      }
    }

    const resetConfirm = this._confirming.has("reset_channel_levels");
    return `
      <div class="panel">
        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:speaker"></ha-icon>Subwoofer</div>
          <div class="toggle-list">
            ${this._renderSwitchRow(e.subwoofer, "Subwoofer On/Off", "mdi:speaker")}
            ${this._renderSwitchRow(e.subwoofer_level_adjust, "Subwoofer Level Adjust", "mdi:speaker-wireless")}
          </div>
          <div class="grid-2">
            ${this._renderSelect(e.subwoofer_output, "Subwoofer Output", "mdi:speaker-wireless", "subwoofer_output")}
            ${this._renderSelect(e.low_pass_filter_lfe, "Low Pass Filter (LFE)", "mdi:sine-wave", "low_pass_filter_lfe")}
          </div>
          ${subSliders.join("")}
        </div>

        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:account-voice"></ha-icon>Channels & Dialogue</div>
          ${channelLevelSliders}
          ${this._renderSwitchRow(e.dialog_level_adjust, "Dialog Level Adjust", "mdi:microphone-variant")}
          ${this._renderNumberSlider(e.dialog_level, "Dialog Level", "mdi:account-voice", "dB")}
          ${this._renderSelect(e.dialogue_enhancer, "Dialogue Enhancer", "mdi:account-voice", "dialogue_enhancer")}
        </div>

        ${
          distanceSliders.length
            ? `
          <div class="section">
            <div class="section-title"><ha-icon icon="mdi:ruler"></ha-icon>Speaker Distances</div>
            ${distanceSliders.join("")}
          </div>
        `
            : ""
        }

        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:equalizer"></ha-icon>Tone, Delay & Restorer</div>
          ${this._renderSwitchRow(e.tone_control, "Tone Control", "mdi:tune")}
          ${this._renderNumberSlider(e.bass, "Bass", "mdi:equalizer", "dB")}
          ${this._renderNumberSlider(e.treble, "Treble", "mdi:equalizer", "dB")}
          ${this._renderNumberSlider(e.audio_delay, "Audio Delay", "mdi:timer-outline", "ms")}
          ${this._renderSelect(e.audio_restorer, "Audio Restorer", "mdi:music-note-plus", "audio_restorer")}
          ${
            e.reset_channel_levels
              ? `
            <div class="action-row" style="margin-top:4px;">
              <button type="button" class="action-btn danger ${resetConfirm ? "confirming" : ""}" data-confirm-key="reset_channel_levels" data-button-entity="${escapeHtml(
                  e.reset_channel_levels
                )}">
                <ha-icon icon="mdi:restore"></ha-icon>
                ${resetConfirm ? "Tap Again to Reset Trims" : "Reset Channel Levels"}
              </button>
            </div>
          `
              : ""
          }
        </div>
      </div>
    `;
  }

  _renderAudysseyTab(e) {
    const presetSt = this._stateObj(e.speaker_preset);
    const presetHtml = presetSt
      ? `
        <div class="field">
          <label><ha-icon icon="mdi:speaker-multiple"></ha-icon>Speaker Preset</label>
          <div class="seg-group">
            ${(presetSt.attributes?.options || ["preset_1", "preset_2"])
              .map(
                (opt) => `
              <button type="button" class="seg-btn ${presetSt.state === opt ? "active" : ""}" data-seg-entity="${escapeHtml(
                  e.speaker_preset
                )}" data-seg-opt="${escapeHtml(opt)}">${escapeHtml(formatOptionLabel(opt))}</button>
            `
              )
              .join("")}
          </div>
        </div>
      `
      : "";

    return `
      <div class="panel">
        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:sine-wave"></ha-icon>Room Calibration</div>
          ${presetHtml}
          <div class="grid-2">
            ${this._renderSelect(e.audyssey_multeq_xt32, "Audyssey MultEQ XT32", "mdi:sine-wave")}
            ${this._renderSelect(e.dirac_live_filter, "Dirac Live Filter", "mdi:waveform")}
          </div>
        </div>

        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:volume-equal"></ha-icon>Dynamic Processing</div>
          <div class="toggle-list">
            ${this._renderSwitchRow(e.audyssey_dynamic_eq, "Audyssey Dynamic EQ", "mdi:equalizer")}
            ${this._renderSwitchRow(e.audyssey_lfc, "Audyssey LFC", "mdi:wave")}
          </div>
          ${this._renderNumberSlider(e.audyssey_lfc_containment, "LFC Containment", "mdi:wave", "")}
          <div class="grid-2">
            ${this._renderSelect(e.audyssey_dynamic_volume, "Dynamic Volume", "mdi:volume-equal")}
            ${this._renderSelect(e.reference_level_offset, "Reference Level Offset", "mdi:tune-vertical")}
          </div>
          ${this._renderSelect(
            e.surround_level_compensation,
            "Surround Level Compensation",
            "mdi:surround-sound"
          )}
        </div>

        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:movie-filter"></ha-icon>Surround Effects</div>
          <div class="toggle-list">
            ${this._renderSwitchRow(e.cinema_eq, "Cinema EQ", "mdi:movie-filter")}
            ${this._renderSwitchRow(e.loudness_management, "Loudness Management", "mdi:volume-high")}
            ${this._renderSwitchRow(e.speaker_virtualizer, "Speaker Virtualizer", "mdi:surround-sound-5-1")}
          </div>
        </div>
      </div>
    `;
  }

  _renderDeviceTab(e) {
    const standbyConfirm = this._confirming.has("system_standby");
    return `
      <div class="panel">
        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:video-input-hdmi"></ha-icon>HDMI & Bluetooth</div>
          <div class="grid-2">
            ${this._renderSelect(e.hdmi_monitor_output, "HDMI Monitor Output", "mdi:video-input-hdmi", "hdmi_monitor_output")}
            ${this._renderSelect(e.hdmi_video_mode, "HDMI Video Mode", "mdi:television-play")}
            ${this._renderSelect(e.hdmi_audio_output, "HDMI Audio Output", "mdi:audio-video")}
            ${this._renderSelect(e.bluetooth_transmitter, "Bluetooth Transmitter", "mdi:bluetooth-audio")}
          </div>
        </div>

        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:cog-outline"></ha-icon>Power, Display & Sleep</div>
          <div class="grid-2">
            ${this._renderSelect(e.eco_mode, "Eco Mode", "mdi:leaf")}
            ${this._renderSelect(e.display_dimmer, "Display Dimmer", "mdi:brightness-6")}
          </div>
          ${this._renderSelect(e.auto_standby, "Auto Standby", "mdi:timer-off-outline")}
          ${this._renderNumberSlider(e.main_zone_sleep_timer, "Main Zone Sleep Timer", "mdi:sleep", "min")}
          ${this._renderSwitchRow(e.all_zone_stereo, "All Zone Stereo", "mdi:speaker-group")}
        </div>

        <div class="section">
          <div class="section-title"><ha-icon icon="mdi:wrench-outline"></ha-icon>System Actions</div>
          <div class="action-row">
            ${
              e.refresh_state
                ? `
              <button type="button" class="action-btn" data-button-entity="${escapeHtml(e.refresh_state)}">
                <ha-icon icon="mdi:refresh"></ha-icon>Refresh State
              </button>
            `
                : ""
            }
            ${
              e.system_standby
                ? `
              <button type="button" class="action-btn danger ${standbyConfirm ? "confirming" : ""}" data-confirm-key="system_standby" data-button-entity="${escapeHtml(
                    e.system_standby
                  )}">
                <ha-icon icon="mdi:power-standby"></ha-icon>
                ${standbyConfirm ? "Tap Again for Standby" : "System Standby"}
              </button>
            `
                : ""
            }
          </div>
        </div>
      </div>
    `;
  }

  _renderZoneBlock(zoneNum, mpEid, srcEid, sleepEid, e) {
    const st = this._stateObj(mpEid);
    if (!st) return "";
    const isOn = st.state === "on";
    const qsBtns = [1, 2, 3, 4]
      .map((slot) => {
        const bid = e[`zone_${zoneNum}_quick_select_${slot}`];
        if (!bid) return "";
        return `<button type="button" class="qs-btn" data-button-entity="${escapeHtml(bid)}">QS ${slot}</button>`;
      })
      .join("");
    return `
      <div class="section">
        <div class="zone-head">
          <span class="zone-title">
            <ha-icon icon="mdi:speaker-multiple" style="color:${isOn ? "var(--dx-accent)" : "var(--dx-text-sec)"}"></ha-icon>
            Zone ${zoneNum}
          </span>
          <button
            type="button"
            class="power-btn ${isOn ? "on" : ""}"
            style="width:34px;height:34px;"
            data-power-entity="${escapeHtml(mpEid)}"
            title="Toggle Zone ${zoneNum} Power"
          >
            <ha-icon icon="mdi:power"></ha-icon>
          </button>
        </div>
        ${this._renderVolumeBlock(mpEid)}
        ${this._renderSelect(srcEid, `Zone ${zoneNum} Source`, "mdi:import")}
        ${qsBtns ? `<div class="qs-grid">${qsBtns}</div>` : ""}
        ${this._renderNumberSlider(sleepEid, `Zone ${zoneNum} Sleep Timer`, "mdi:sleep", "min")}
      </div>
    `;
  }

  _renderZonesTab(e) {
    const z2 = e.zone_2
      ? this._renderZoneBlock(2, e.zone_2, e.zone_2_input_source, e.zone_2_sleep_timer, e)
      : "";
    const z3 = e.zone_3
      ? this._renderZoneBlock(3, e.zone_3, e.zone_3_input_source, e.zone_3_sleep_timer, e)
      : "";
    if (!z2 && !z3) {
      return `<div class="empty-state">No Zone 2 or Zone 3 entities enabled.</div>`;
    }
    return `<div class="panel">${z2}${z3}</div>`;
  }

  _render(e) {
    if (!e) {
      this.shadowRoot.innerHTML = `
        <style>${CARD_STYLES}</style>
        <ha-card>
          <div class="empty-state">
            No Denon AVR-X3800H entity found. Open the card editor to select your Main Zone media player.
          </div>
        </ha-card>
      `;
      return;
    }

    const tabs = this._getVisibleTabs(e);
    if (!tabs.some((t) => t.id === this._activeTab)) {
      this._activeTab = tabs[0].id;
    }

    const mainSt = this._stateObj(e.main_zone);
    const isOn = mainSt?.state === "on";
    const attrs = mainSt?.attributes || {};
    const defaultTitle = (attrs.friendly_name || "Denon AVR-X3800H").replace(/\s+Main Zone$/i, "");
    const title = this._config.name || defaultTitle;
    const subtitleParts = [];
    if (isOn) {
      if (attrs.source) subtitleParts.push(attrs.source);
      if (attrs.sound_mode) subtitleParts.push(attrs.sound_mode);
    } else {
      subtitleParts.push("Standby");
    }

    const telnetSt = this._stateObj(e.telnet_connection);
    const connState = telnetSt?.state || "";

    // Signal Badge Pills
    let signalHtml = "";
    if (this._config.show_signal_badge) {
      const pills = [];
      const fmt = this._stateObj(e.audio_format)?.state || attrs.audio_format;
      const rate = this._stateObj(e.audio_sample_rate)?.state || attrs.audio_sample_rate;
      const chans = this._stateObj(e.audio_input_channels)?.state || attrs.audio_input_signal;
      const preset = this._stateObj(e.speaker_preset)?.state || attrs.speaker_preset;
      const subSt = this._stateObj(e.subwoofer)?.state;

      if (fmt && fmt !== "unknown" && fmt !== "unavailable") {
        pills.push(`<span class="pill active"><ha-icon icon="mdi:surround-sound"></ha-icon>${escapeHtml(fmt)}</span>`);
      }
      if (rate && rate !== "unknown" && rate !== "unavailable") {
        pills.push(`<span class="pill"><ha-icon icon="mdi:sine-wave"></ha-icon>${escapeHtml(rate)}</span>`);
      }
      if (chans && chans !== "unknown" && chans !== "unavailable") {
        pills.push(`<span class="pill"><ha-icon icon="mdi:speaker-multiple"></ha-icon>Sig ${escapeHtml(chans)}</span>`);
      }
      if (preset && preset !== "unknown" && preset !== "unavailable") {
        pills.push(
          `<span class="pill"><ha-icon icon="mdi:tune"></ha-icon>${escapeHtml(formatOptionLabel(preset))}</span>`
        );
      }
      if (subSt === "on" || subSt === "off") {
        pills.push(
          `<span class="pill ${subSt === "on" ? "active" : ""}"><ha-icon icon="mdi:speaker"></ha-icon>Sub ${
            subSt === "on" ? "On" : "Off"
          }</span>`
        );
      }
      if (pills.length) {
        signalHtml = `<div class="signal-strip">${pills.join("")}</div>`;
      }
    }

    let tabBody = "";
    if (this._activeTab === "main") tabBody = this._renderMainTab(e);
    else if (this._activeTab === "audio") tabBody = this._renderAudioTab(e);
    else if (this._activeTab === "audyssey") tabBody = this._renderAudysseyTab(e);
    else if (this._activeTab === "device") tabBody = this._renderDeviceTab(e);
    else if (this._activeTab === "zones") tabBody = this._renderZonesTab(e);

    const tabsHtml =
      tabs.length > 1
        ? `
        <div class="tabs" role="tablist">
          ${tabs
            .map(
              (t) => `
            <button type="button" class="tab-btn ${t.id === this._activeTab ? "active" : ""}" role="tab" aria-selected="${
                t.id === this._activeTab ? "true" : "false"
              }" data-tab="${t.id}">
              <ha-icon icon="${t.icon}"></ha-icon>
              <span>${escapeHtml(t.label)}</span>
            </button>
          `
            )
            .join("")}
        </div>
      `
        : "";

    this.shadowRoot.innerHTML = `
      <style>${CARD_STYLES}</style>
      <ha-card>
        <div class="card-wrap">
          <div class="header">
            <div class="title-block">
              <div class="avr-icon ${isOn ? "on" : ""}">
                <ha-icon icon="mdi:audio-video"></ha-icon>
              </div>
              <div class="title-meta">
                <div class="title-row">
                  <span class="title">${escapeHtml(title)}</span>
                  ${
                    e.telnet_connection
                      ? `<span class="conn-dot ${escapeHtml(connState)}" title="Telnet: ${escapeHtml(
                          connState || "unknown"
                        )}" data-more-info="${escapeHtml(e.telnet_connection)}"></span>`
                      : ""
                  }
                </div>
                <div class="subtitle">${escapeHtml(subtitleParts.join(" · "))}</div>
              </div>
            </div>
            <button type="button" class="power-btn ${isOn ? "on" : ""}" data-power-entity="${escapeHtml(
      e.main_zone
    )}" title="Toggle Main Zone Power">
              <ha-icon icon="mdi:power"></ha-icon>
            </button>
          </div>
          ${signalHtml}
          ${tabsHtml}
          ${tabBody}
        </div>
      </ha-card>
    `;

    this._bindEvents();
  }

  _bindEvents() {
    const root = this.shadowRoot;
    if (!root) return;

    // Tabs
    root.querySelectorAll("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._activeTab = btn.dataset.tab;
        this._renderIfNeeded(true);
      });
    });

    // More info dot
    root.querySelectorAll("[data-more-info]").forEach((el) => {
      el.addEventListener("click", () => this._fireMoreInfo(el.dataset.moreInfo));
    });

    // Power buttons
    root.querySelectorAll("[data-power-entity]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const eid = btn.dataset.powerEntity;
        const isOn = this._stateObj(eid)?.state === "on";
        this._callService("media_player", isOn ? "turn_off" : "turn_on", { entity_id: eid });
      });
    });

    // Mute buttons
    root.querySelectorAll("[data-mute-entity]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const eid = btn.dataset.muteEntity;
        const muted = Boolean(this._stateObj(eid)?.attributes?.is_volume_muted);
        this._callService("media_player", "volume_mute", {
          entity_id: eid,
          is_volume_muted: !muted,
        });
      });
    });

    // Volume step buttons
    root.querySelectorAll("[data-vol-step]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const eid = btn.dataset.volEntity;
        const dir = Number(btn.dataset.volStep);
        this._callService("media_player", dir > 0 ? "volume_up" : "volume_down", {
          entity_id: eid,
        });
      });
    });

    // Volume sliders
    root.querySelectorAll("[data-vol-slider]").forEach((slider) => {
      const eid = slider.dataset.volSlider;
      const maxRaw = Number(slider.dataset.volMax || 98);
      const clearDrag = () => {
        if (this._draggingEntity === eid) {
          this._draggingEntity = null;
        }
      };
      slider.addEventListener("input", () => {
        this._draggingEntity = eid;
        const raw = Number(slider.value);
        const readout = root.querySelector(`[data-vol-readout="${CSS.escape(eid)}"]`);
        const rawEl = root.querySelector(`[data-vol-raw="${CSS.escape(eid)}"]`);
        if (readout) readout.textContent = formatDb(raw - 80);
        if (rawEl) rawEl.textContent = `${raw.toFixed(Number(slider.step) < 1 ? 1 : 0)} / ${maxRaw.toFixed(0)}`;
      });
      slider.addEventListener("change", () => {
        const raw = Number(slider.value);
        clearDrag();
        const level = maxRaw > 0 ? Math.max(0, Math.min(1, raw / maxRaw)) : 0;
        this._callService("media_player", "volume_set", {
          entity_id: eid,
          volume_level: Number(level.toFixed(4)),
        });
      });
      slider.addEventListener("pointerup", clearDrag);
      slider.addEventListener("pointercancel", clearDrag);
      slider.addEventListener("blur", clearDrag);
    });

    // Number sliders
    root.querySelectorAll("[data-number-entity]").forEach((slider) => {
      const eid = slider.dataset.numberEntity;
      const unit = slider.dataset.numberUnit || "";
      const clearDrag = () => {
        if (this._draggingEntity === eid) {
          this._draggingEntity = null;
        }
      };
      slider.addEventListener("input", () => {
        this._draggingEntity = eid;
        const val = Number(slider.value);
        const valEl = root.querySelector(`[data-slider-val="${CSS.escape(eid)}"]`);
        if (valEl) {
          valEl.textContent = formatNumberVal(val, unit);
        }
      });
      slider.addEventListener("change", () => {
        const val = Number(slider.value);
        clearDrag();
        this._callService("number", "set_value", { entity_id: eid, value: val });
      });
      slider.addEventListener("pointerup", clearDrag);
      slider.addEventListener("pointercancel", clearDrag);
      slider.addEventListener("blur", clearDrag);
    });

    // Switches
    root.querySelectorAll("[data-switch-entity]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const eid = btn.dataset.switchEntity;
        const isOn = this._stateObj(eid)?.state === "on";
        this._callService("switch", isOn ? "turn_off" : "turn_on", { entity_id: eid });
      });
    });

    // Selects
    root.querySelectorAll("[data-select-entity]").forEach((sel) => {
      sel.addEventListener("change", () => {
        const eid = sel.dataset.selectEntity;
        if (!sel.value) return;
        this._callService("select", "select_option", {
          entity_id: eid,
          option: sel.value,
        });
      });
    });

    // Segmented selects (Speaker Preset)
    root.querySelectorAll("[data-seg-entity]").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._callService("select", "select_option", {
          entity_id: btn.dataset.segEntity,
          option: btn.dataset.segOpt,
        });
      });
    });

    // Buttons (with optional 2-tap confirmation)
    root.querySelectorAll("[data-button-entity]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const eid = btn.dataset.buttonEntity;
        const confirmKey = btn.dataset.confirmKey;
        if (confirmKey) {
          if (!this._confirming.has(confirmKey)) {
            const timer = setTimeout(() => {
              this._confirming.delete(confirmKey);
              this._renderIfNeeded(true);
            }, 3500);
            this._confirming.set(confirmKey, timer);
            this._renderIfNeeded(true);
            return;
          }
          clearTimeout(this._confirming.get(confirmKey));
          this._confirming.delete(confirmKey);
          this._renderIfNeeded(true);
        }
        this._callService("button", "press", { entity_id: eid });
      });
    });
  }
}

/* --------------------------------------------------------------------------
 * Visual Card Editor
 * -------------------------------------------------------------------------- */

const EDITOR_STYLES = `
  :host {
    display: block;
    color: var(--primary-text-color, #e1e1e1);
    font-family: var(--paper-font-body1_-_font-family, inherit);
  }
  .editor {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 4px 0;
  }
  .row {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .row label {
    font-size: 12px;
    font-weight: 500;
    color: var(--secondary-text-color, #9b9b9b);
  }
  input[type="text"], select {
    width: 100%;
    box-sizing: border-box;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.3));
    background: var(--card-background-color, #1c1c1c);
    color: var(--primary-text-color, #e1e1e1);
    font-family: inherit;
    font-size: 14px;
  }
  .toggles {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding-top: 4px;
  }
  .check-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 13px;
    cursor: pointer;
  }
  .check-row input[type="checkbox"] {
    width: 18px;
    height: 18px;
    accent-color: var(--primary-color, #03a9f4);
    cursor: pointer;
  }
`;

class DenonX3800HCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { ...DEFAULT_CONFIG };
    this._hass = null;
  }

  setConfig(config) {
    this._config = { ...DEFAULT_CONFIG, ...config };
    this._render();
  }

  set hass(hass) {
    const hadHass = Boolean(this._hass);
    this._hass = hass;
    if (!hadHass) {
      this._render();
    }
  }

  _emit(patch) {
    this._config = { ...this._config, ...patch };
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        bubbles: true,
        composed: true,
        detail: { config: this._config },
      })
    );
  }

  _render() {
    const mains = findMainZoneEntities(this._hass);
    const currentEntity = this._config.entity || "";
    const entityOptions = [
      `<option value="" ${!currentEntity ? "selected" : ""}>Auto-detect first Denon AVR-X3800H</option>`,
      ...mains.map((eid) => {
        const fname = this._hass?.states?.[eid]?.attributes?.friendly_name || eid;
        return `<option value="${escapeHtml(eid)}" ${eid === currentEntity ? "selected" : ""}>${escapeHtml(
          fname
        )} (${escapeHtml(eid)})</option>`;
      }),
    ];
    if (currentEntity && !mains.includes(currentEntity)) {
      entityOptions.push(
        `<option value="${escapeHtml(currentEntity)}" selected>${escapeHtml(currentEntity)}</option>`
      );
    }

    const toggles = [
      ["show_signal_badge", "Show Live Signal Badge in Header"],
      ["show_quick_sub", "Show Subwoofer Quick Control on Main Tab"],
      ["show_distances", "Show Speaker Distances in Sub & Audio Tab"],
      ["show_audio_tab", "Show Sub & Audio Tab"],
      ["show_audyssey_tab", "Show Audyssey / Dirac Tab"],
      ["show_device_tab", "Show Video & System Tab"],
      ["show_zones_tab", "Show Zones Tab (Zone 2 / 3)"],
    ];

    this.shadowRoot.innerHTML = `
      <style>${EDITOR_STYLES}</style>
      <div class="editor">
        <div class="row">
          <label>Main Zone Entity</label>
          <select data-key="entity">${entityOptions.join("")}</select>
        </div>
        <div class="row">
          <label>Custom Card Title (optional)</label>
          <input type="text" data-key="name" value="${escapeHtml(this._config.name || "")}" placeholder="Denon AVR-X3800H" />
        </div>
        <div class="row">
          <label>Default Tab</label>
          <select data-key="default_tab">
            ${[
              ["main", "Main"],
              ["audio", "Sub & Audio"],
              ["audyssey", "Audyssey"],
              ["device", "Video & System"],
              ["zones", "Zones"],
            ]
              .map(
                ([val, lbl]) =>
                  `<option value="${val}" ${this._config.default_tab === val ? "selected" : ""}>${lbl}</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="row">
          <label>Subwoofer Level Sliders to Show</label>
          <select data-key="subwoofers" data-type="number">
            ${[1, 2, 3, 4]
              .map(
                (n) =>
                  `<option value="${n}" ${Number(this._config.subwoofers) === n ? "selected" : ""}>${n} Subwoofer${
                    n > 1 ? "s" : ""
                  }</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="toggles">
          ${toggles
            .map(
              ([key, lbl]) => `
            <label class="check-row">
              <span>${lbl}</span>
              <input type="checkbox" data-check="${key}" ${this._config[key] ? "checked" : ""} />
            </label>
          `
            )
            .join("")}
        </div>
      </div>
    `;

    this.shadowRoot.querySelectorAll("[data-key]").forEach((el) => {
      const eventName = el.tagName === "INPUT" ? "input" : "change";
      el.addEventListener(eventName, () => {
        const val = el.dataset.type === "number" ? Number(el.value) : el.value;
        this._emit({ [el.dataset.key]: val });
      });
    });

    this.shadowRoot.querySelectorAll("[data-check]").forEach((el) => {
      el.addEventListener("change", () => {
        this._emit({ [el.dataset.check]: el.checked });
      });
    });
  }
}

if (!customElements.get(CARD_TAG)) {
  customElements.define(CARD_TAG, DenonX3800HCard);
}
if (!customElements.get(EDITOR_TAG)) {
  customElements.define(EDITOR_TAG, DenonX3800HCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === CARD_TAG)) {
  window.customCards.push({
    type: CARD_TAG,
    name: "Denon AVR-X3800H Card",
    description:
      "Tabbed AVR remote card with live signal badges, Subwoofer & Audio controls, Audyssey/Dirac, Video/System, and Zone 2/3.",
    preview: true,
    documentationURL: "https://github.com/sanderbrauns/ha-denon-x3800h",
  });
}

console.info(
  `%c DENON-X3800H-CARD %c v${CARD_VERSION} `,
  "color:#fff;background:#03a9f4;font-weight:700;padding:2px 6px;border-radius:4px 0 0 4px;",
  "color:#03a9f4;background:#1c1c1c;font-weight:600;padding:2px 6px;border-radius:0 4px 4px 0;border:1px solid #03a9f4;"
);
