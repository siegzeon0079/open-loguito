(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory();
  } else {
    root.PlcSimCoreValues = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  const BASE_DIGITAL_RANGES = { I: 24, Q: 20, M: 64 };
  const BASE_ANALOG_RANGES = { AI: 8, AQ: 8, AM: 64 };
  const ADDRESS_RE = /^([A-Za-z]+)(\d+)$/;

  const DEFAULT_COUNTER_MAX = 999999;
  const LARGE_SORT_INDEX = Number.MAX_SAFE_INTEGER;

  const CORE_OPCODE_SYNONYMS = {
    TOGGLE: "PULSE",
    TON_TOF: "TON/TOF",
    ASYNC_PULSE: "APULSE",
    WIPING: "WIPE",
    AAMP: "AMPLIFIER"
  };

  const SUPPORTED_OPCODES = new Set([
    "AND", "AND_EDGE", "NAND", "NAND_EDGE", "OR", "NOR", "XOR", "NOT",
    "RS", "SR", "PULSE", "TOGGLE", "WIPE", "WIPING", "R_TRIG", "F_TRIG",
    "TON", "TOF", "TON/TOF", "TON_TOF", "TONR", "TP", "APULSE", "ASYNC_PULSE", "SPULSE", "PULSEGEN",
    "OFF_DELAY_PREWARN",
    "CTU", "CTD", "CTUD", "HOURS", "FREQ",
    "AMPLIFIER", "AAMP", "ACMP", "ATHR", "AMUX", "AMATH", "MOVE", "SINK",
    "MSG",
    "I", "Q", "M", "AI", "AQ", "AM",
    "HI", "LO", "CONTACT", "NC_CONTACT", "COIL", "SET_COIL", "RESET_COIL",
    "ANALOG_CONTACT", "ANALOG_COIL",
    "POWER_RAIL"
  ]);

  const PIN_ALIASES = {
    TON: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    TOF: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    TP: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    TONR: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    "TON/TOF": { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    WIPE: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    OFF_DELAY_PREWARN: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    APULSE: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", RESET: "R" },
    SPULSE: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", RESET: "R" },
    PULSEGEN: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", RESET: "R" },
    CTUD: { CNT: "CU", CU: "CU", UP: "CU", DIR: "DIR", CD: "CD", DOWN: "CD", RESET: "R", LOAD: "LD", ON: "PV", OFF: "OFF" },
    CTU: { CNT: "CU", CU: "CU", TRG: "CU", IN: "CU", RESET: "R", ON: "PV", OFF: "OFF" },
    CTD: { CNT: "CD", CD: "CD", TRG: "CD", IN: "CD", RESET: "R", ON: "PV", OFF: "OFF" },
    HOURS: { R: "R", RESET: "R", EN: "EN", ENABLE: "EN", IN: "EN", RAL: "RAL", RESET_ALL: "RAL" },
    FREQ: { FRE: "FRE", FREQ: "FRE", CNT: "FRE", TRG: "FRE", IN: "FRE" },
    RS: { SET: "S", RESET: "R", R1: "R" },
    SR: { SET: "S", S1: "S", R1: "R" },
    PULSE: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", RESET: "R", SET: "IN", S: "IN" },
    R_TRIG: { TRG: "IN", TRIG: "IN", CLK: "IN", EN: "IN" },
    F_TRIG: { TRG: "IN", TRIG: "IN", CLK: "IN", EN: "IN" },
    ACMP: { X: "AX", IN: "AX", IN1: "AX", Y: "AY", IN2: "AY", THRESHOLD: "AY" },
    ATHR: { IN: "AX", X: "AX", IN1: "AX", TRIG: "AX" },
    AMPLIFIER: { IN: "AX", X: "AX", IN1: "AX" },
    AMUX: { ENABLE: "EN", SELECT1: "S1", SELECT2: "S2", SEL1: "S1", SEL2: "S2", IN1: "AX", IN2: "AY" },
    AMATH: { ENABLE: "EN", X: "IN1", Y: "IN2" },
    MOVE: { ENABLE: "EN", TRG: "EN", IN: "IN", X: "IN", AX: "IN", IN1: "IN", VALUE: "IN" },
    MSG: { ENABLE: "EN", TRG: "EN", IN: "EN" }
  };

  const PIN_DEFAULTS = {
    TON: ["IN", "PT", "R"],
    TOF: ["IN", "PT", "R"],
    TP: ["IN", "PT", "R"],
    TONR: ["IN", "PT", "R"],
    "TON/TOF": ["IN", "PT", "R"],
    WIPE: ["IN", "PT", "R"],
    OFF_DELAY_PREWARN: ["IN", "PT", "R"],
    APULSE: ["IN", "R"],
    SPULSE: ["IN", "R"],
    PULSEGEN: ["IN", "R"],
    CTUD: ["CU", "CD", "R", "LD", "PV"],
    CTU: ["CU", "R", "PV"],
    CTD: ["CD", "R", "PV"],
    HOURS: ["R", "EN", "RAL"],
    FREQ: ["FRE"],
    RS: ["S", "R"],
    SR: ["S", "R"],
    PULSE: ["IN", "R"],
    R_TRIG: ["IN"],
    F_TRIG: ["IN"],
    ACMP: ["AX", "AY"],
    ATHR: ["AX"],
    AMPLIFIER: ["AX"],
    AMUX: ["S1", "S2", "EN", "AX", "AY", "AZ", "AW"],
    AMATH: ["IN1", "IN2", "IN3", "IN4", "EN"],
    MOVE: ["IN", "EN"],
    SINK: ["IN"],
    MSG: ["EN"]
  };

  function normKey(value) {
    return String(value == null ? "" : value).trim().toUpperCase();
  }

  function normalizeOpcode(raw) {
    const key = normKey(raw).replace(/\s+/g, " ");
    if (!key) return "";
    const compact = key.replace(/[\s-]+/g, "_");
    if (CORE_OPCODE_SYNONYMS[compact]) return CORE_OPCODE_SYNONYMS[compact];
    if (key.includes("/")) return key;
    return compact;
  }

  function parseDurationMs(value, fallback) {
    const zero = fallback === undefined ? 0 : fallback;
    if (value === null || value === undefined || value === "") return zero;
    if (typeof value === "number") return Number.isFinite(value) ? Math.max(0, value) : zero;
    if (typeof value !== "string") return zero;
    let text = value.trim();
    if (!text) return zero;
    text = text.replace(/^T#/i, "").replace(/^TIME#/i, "").trim();
    if (/^[+-]?\d+(?:\.\d+)?$/.test(text)) {
      const num = Number(text);
      return Number.isFinite(num) ? Math.max(0, num) : zero;
    }
    if (/^\d+:\d+(?::\d+)?(?:\.\d+)?$/.test(text)) {
      const parts = text.split(":").map(Number);
      let secs = 0;
      for (const p of parts) secs = secs * 60 + (Number.isFinite(p) ? p : 0);
      return Math.max(0, secs * 1000);
    }
    const units = { d: 86400000, h: 3600000, m: 60000, s: 1000, ms: 1 };
    const re = /(\d+(?:\.\d+)?)\s*(ms|d|h|m|s)/gi;
    let total = 0;
    let matched = false;
    let match;
    while ((match = re.exec(text)) !== null) {
      const num = Number(match[1]);
      const unit = match[2].toLowerCase();
      if (Number.isFinite(num)) {
        total += num * units[unit];
        matched = true;
      }
    }
    if (matched && /^[\d\s.,a-zA-Z]+$/.test(text)) return Math.max(0, total);
    const sMatch = /^S(\d+(?:\.\d+)?)$/i.exec(text);
    if (sMatch) return Math.max(0, Number(sMatch[1]) * 1000);
    const msMatch = /^MS(\d+(?:\.\d+)?)$/i.exec(text);
    if (msMatch) return Math.max(0, Number(msMatch[1]));
    return zero;
  }

  function parseHoursMinutesMs(value, fallback) {
    const zero = fallback === undefined ? 0 : fallback;
    if (value === null || value === undefined || value === "") return zero;
    if (typeof value === "number") {
      const milliseconds = value * 3600000;
      return Number.isFinite(milliseconds) ? Math.max(0, milliseconds) : zero;
    }
    if (value && typeof value === "object") {
      if (value.hours === undefined && value.minutes === undefined) return zero;
      const hours = asNumber(value.hours, 0);
      const minutes = asNumber(value.minutes, 0);
      const milliseconds = hours * 3600000 + minutes * 60000;
      return Number.isFinite(milliseconds) ? Math.max(0, milliseconds) : zero;
    }
    if (typeof value !== "string") return zero;
    const text = value.trim().replace(/^T#/i, "").replace(/^TIME#/i, "").trim();
    const clock = /^(\d+(?:\.\d+)?):(\d+(?:\.\d+)?)(?:h)?$/i.exec(text);
    if (clock) {
      const hours = Number(clock[1]);
      const minutes = Number(clock[2]);
      const milliseconds = hours * 3600000 + minutes * 60000;
      return Number.isFinite(milliseconds) ? Math.max(0, milliseconds) : zero;
    }
    if (/^[+-]?\d+(?:\.\d+)?$/.test(text)) {
      const hours = Number(text);
      const milliseconds = hours * 3600000;
      return Number.isFinite(milliseconds) ? Math.max(0, milliseconds) : zero;
    }
    const milliseconds = parseDurationMs(text, zero);
    return Number.isFinite(milliseconds) ? Math.max(0, milliseconds) : zero;
  }

  function asBool(value) {
    if (typeof value === "number") return Number.isFinite(value) && value !== 0;
    if (typeof value === "string") {
      const s = value.trim().toLowerCase();
      if (s === "" || s === "0" || s === "false" || s === "off" || s === "no") return false;
      if (s === "true" || s === "on" || s === "yes") return true;
      const n = Number(s);
      return Number.isFinite(n) ? n !== 0 : true;
    }
    return Boolean(value);
  }

  function asNumber(value, fallback) {
    const fb = fallback === undefined ? 0 : fallback;
    if (typeof value === "number") return Number.isFinite(value) ? value : fb;
    if (typeof value === "boolean") return value ? 1 : 0;
    if (typeof value === "string" && value.trim() !== "") {
      const n = Number(value.trim());
      if (Number.isFinite(n)) return n;
    }
    return fb;
  }

  function cloneValue(value) {
    if (Array.isArray(value)) return value.map(cloneValue);
    if (value && typeof value === "object") {
      const out = {};
      for (const key of Object.keys(value)) out[key] = cloneValue(value[key]);
      return out;
    }
    return value;
  }

  function normalizeAddress(addr) {
    if (addr === null || addr === undefined) return "";
    return String(addr).trim().toUpperCase().replace(/\s+/g, "");
  }

  function canonicalDeclaredAddress(addr) {
    if (addr === null || addr === undefined) return "";
    const raw = String(addr).trim().replace(/\s+/g, "");
    if (!raw) return "";
    // Simple prefix-range addresses stay canonical uppercase; symbolic and
    // dot/colon tags preserve their declared spelling for cross-vendor IR.
    return ADDRESS_RE.test(raw) ? raw.toUpperCase() : raw;
  }

  function parseAddress(addr) {
    const text = normalizeAddress(addr);
    const m = ADDRESS_RE.exec(text);
    if (!m) return null;
    return { text, prefix: m[1], number: Number(m[2]) };
  }

  function getParam(block, names, fallback) {
    const params = block.params || {};
    for (const name of names) {
      if (Object.prototype.hasOwnProperty.call(params, name) && params[name] !== undefined && params[name] !== null) {
        return params[name];
      }
      const target = name.replace(/[_\-\s]/g, "").toUpperCase();
      for (const key of Object.keys(params)) {
        if (key.replace(/[_\-\s]/g, "").toUpperCase() === target) {
          const val = params[key];
          if (val !== undefined && val !== null) return val;
        }
      }
    }
    return fallback;
  }

  function getNumberParam(block, names, fallback) {
    return asNumber(getParam(block, names, fallback), fallback);
  }

  function getTimeParam(block, names, fallback) {
    return parseDurationMs(getParam(block, names, fallback), fallback || 0);
  }
  return {
    BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, ADDRESS_RE, DEFAULT_COUNTER_MAX, LARGE_SORT_INDEX,
    CORE_OPCODE_SYNONYMS, SUPPORTED_OPCODES, PIN_ALIASES, PIN_DEFAULTS,
    normKey, normalizeOpcode, parseDurationMs, parseHoursMinutesMs, asBool, asNumber, cloneValue,
    normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam,
    getNumberParam, getTimeParam
  };
});
