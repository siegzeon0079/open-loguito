/* Vendor-agnostic IEC 61131-3 scan-cycle simulation core (zero dependencies).
 * Works as a classic browser <script>, an ES module import (Node), and CommonJS.
 * Deterministic scan-cycle engine: no DOM, no timers, no Date.now(), no network access.
 * Canonical program contract: SimProgramIR { nodes, edges, io, postScanHook }.
 */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module && module.exports) {
    module.exports = api;
    module.exports.PlcSimEngine = api.PlcSimEngine;
    module.exports.loadIR = api.loadIR;
    module.exports.parseDurationMs = api.parseDurationMs;
    module.exports.evaluateMathFormula = api.evaluateMathFormula;
    module.exports.SUPPORTED_OPCODES = api.SUPPORTED_OPCODES;
  } else {
    root.PlcSimCore = api;
    root.PlcSimEngine = api.PlcSimEngine;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const BASE_DIGITAL_RANGES = { I: 24, Q: 20, M: 64 };
  const BASE_ANALOG_RANGES = { AI: 8, AQ: 8, AM: 64 };
  const ADDRESS_RE = /^([A-Za-z]+)(\d+)$/;

  const DEFAULT_COUNTER_MAX = 10000 - 1;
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
    "CTU", "CTD", "CTUD",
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

  class PlcSimEngine {
    constructor(program) {
      this.program = { name: "", kind: "program", hardware: "", blocks: [], connections: [], source: null };
      this.blocks = [];
      this.connections = [];
      this.blocksByKey = new Map();
      this.incomingByKey = new Map();
      this.blockStates = {};
      this.blockOutputs = {};
      this.digital = {};
      this.analog = {};
      this.manualOverrides = {};
      this.runtimeWarnings = [];
      this.loadWarnings = [];
      this.unsupportedBlocks = [];
      this.inputs = [];
      this.outputs = [];
      this.analogs = [];
      this.digitalInputs = [];
      this.digitalOutputs = [];
      this.analogInputs = [];
      this.analogOutputs = [];
      this.unwiredMarkers = [];
      this.entryBlocks = [];
      this.scanOrder = [];
      this.scanCount = 0;
      this.simTimeMs = 0;
      this.hardware = "";
      this.postScanHook = null;
      this.irIo = null;
      this.divZeroValue = 0;
      this._ioRegistry = new Map();
      this._analogMeta = {};
      this._cachedSnapshot = null;
      this._hookPatch = null;
      this._digitalRanges = Object.assign({}, BASE_DIGITAL_RANGES);
      this._analogRanges = Object.assign({}, BASE_ANALOG_RANGES);
      this._digitalInputPrefixes = new Set(["I"]);
      this._digitalOutputPrefixes = new Set(["Q"]);
      this._digitalMarkerPrefixes = new Set(["M"]);
      this._analogInputPrefixes = new Set(["AI"]);
      this._analogOutputPrefixes = new Set(["AQ"]);
      this._analogMarkerPrefixes = new Set(["AM"]);
      this._initRuntime();
      if (program !== undefined && program !== null) {
        if (typeof program !== "object" || (!Array.isArray(program.nodes) && !Array.isArray(program.edges))) {
          throw new TypeError("PlcSimEngine expects a canonical SimProgramIR passed to loadIR(ir)");
        }
        this.loadIR(program);
      }
    }

    _configureAddressRanges(io) {
      this._digitalRanges = Object.assign({}, BASE_DIGITAL_RANGES);
      this._analogRanges = Object.assign({}, BASE_ANALOG_RANGES);
      this._ioRegistry = new Map();
      this._analogMeta = {};
      this._digitalInputPrefixes = new Set(["I"]);
      this._digitalOutputPrefixes = new Set(["Q"]);
      this._digitalMarkerPrefixes = new Set(["M"]);
      this._analogInputPrefixes = new Set(["AI"]);
      this._analogOutputPrefixes = new Set(["AQ"]);
      this._analogMarkerPrefixes = new Set(["AM"]);
      if (io && typeof io === "object" && io.ranges && typeof io.ranges === "object") {
        const dRanges = io.ranges.digital && typeof io.ranges.digital === "object" ? io.ranges.digital : {};
        const aRanges = io.ranges.analog && typeof io.ranges.analog === "object" ? io.ranges.analog : {};
        for (const prefix of Object.keys(dRanges)) {
          const max = Number(dRanges[prefix]);
          if (Number.isFinite(max) && max > 0) this._digitalRanges[prefix] = Math.round(max);
        }
        for (const prefix of Object.keys(aRanges)) {
          const max = Number(aRanges[prefix]);
          if (Number.isFinite(max) && max > 0) this._analogRanges[prefix] = Math.round(max);
        }
        for (const prefix of Array.isArray(io.ranges.digitalInputPrefixes) ? io.ranges.digitalInputPrefixes : []) {
          this._digitalInputPrefixes.add(String(prefix).toUpperCase());
        }
        for (const prefix of Array.isArray(io.ranges.digitalOutputPrefixes) ? io.ranges.digitalOutputPrefixes : []) {
          this._digitalOutputPrefixes.add(String(prefix).toUpperCase());
        }
        for (const prefix of Array.isArray(io.ranges.digitalMarkerPrefixes) ? io.ranges.digitalMarkerPrefixes : []) {
          this._digitalMarkerPrefixes.add(String(prefix).toUpperCase());
        }
        for (const prefix of Array.isArray(io.ranges.analogInputPrefixes) ? io.ranges.analogInputPrefixes : []) {
          this._analogInputPrefixes.add(String(prefix).toUpperCase());
        }
        for (const prefix of Array.isArray(io.ranges.analogOutputPrefixes) ? io.ranges.analogOutputPrefixes : []) {
          this._analogOutputPrefixes.add(String(prefix).toUpperCase());
        }
      }
      const register = (addr, kind) => {
        const parsed = parseAddress(addr);
        if (!parsed) return;
        const analog = kind === "analogInput" || kind === "analogOutput";
        if (analog) {
          const existing = this._analogRanges[parsed.prefix];
          this._analogRanges[parsed.prefix] = Math.max(existing || 0, parsed.number, existing ? 0 : 64);
          if (kind === "analogInput") this._analogInputPrefixes.add(parsed.prefix);
          if (kind === "analogOutput") this._analogOutputPrefixes.add(parsed.prefix);
        } else {
          const existing = this._digitalRanges[parsed.prefix];
          this._digitalRanges[parsed.prefix] = Math.max(existing || 0, parsed.number, existing ? 0 : 64);
          if (kind === "digitalInput") this._digitalInputPrefixes.add(parsed.prefix);
          if (kind === "digitalOutput") this._digitalOutputPrefixes.add(parsed.prefix);
          if (kind === "digitalMarker") this._digitalMarkerPrefixes.add(parsed.prefix);
        }
      };
      if (!io || typeof io !== "object") return;
      for (const addr of Array.isArray(io.digitalInputs) ? io.digitalInputs : []) register(addr, "digitalInput");
      for (const addr of Array.isArray(io.digitalOutputs) ? io.digitalOutputs : []) register(addr, "digitalOutput");
      for (const addr of Array.isArray(io.analogInputs) ? io.analogInputs : []) register(addr, "analogInput");
      for (const addr of Array.isArray(io.analogOutputs) ? io.analogOutputs : []) register(addr, "analogOutput");
      for (const addr of Array.isArray(io.markers) ? io.markers : []) register(addr, "digitalMarker");

      const declare = (addr, kind) => {
        const text = canonicalDeclaredAddress(addr);
        if (!text) return;
        const analog = kind === "analogInput" || kind === "analogOutput";
        const key = text.toLowerCase();
        if (!this._ioRegistry.has(key)) {
          this._ioRegistry.set(key, { text, prefix: "", number: 0, analog, kind, declared: true });
        }
      };
      for (const addr of Array.isArray(io.digitalInputs) ? io.digitalInputs : []) declare(addr, "digitalInput");
      for (const addr of Array.isArray(io.digitalOutputs) ? io.digitalOutputs : []) declare(addr, "digitalOutput");
      for (const addr of Array.isArray(io.analogInputs) ? io.analogInputs : []) declare(addr, "analogInput");
      for (const addr of Array.isArray(io.analogOutputs) ? io.analogOutputs : []) declare(addr, "analogOutput");
      for (const addr of Array.isArray(io.markers) ? io.markers : []) declare(addr, "digitalMarker");

      const rawMeta = io.analogMeta && typeof io.analogMeta === "object" ? io.analogMeta : {};
      for (const key of Object.keys(rawMeta)) {
        const raw = rawMeta[key] && typeof rawMeta[key] === "object" ? rawMeta[key] : {};
        const min = Number(raw.min);
        const max = Number(raw.max);
        const step = Number(raw.step);
        const declaredMetaAddr = this._resolveIoAddress(key);
        const metaKey = declaredMetaAddr ? declaredMetaAddr.text : canonicalDeclaredAddress(key);
        this._analogMeta[metaKey] = {
          min: Number.isFinite(min) ? min : 0,
          max: Number.isFinite(max) ? max : 1000,
          step: Number.isFinite(step) && step > 0 ? step : 1
        };
      }
    }

    _resolveIoAddress(addr) {
      if (addr === null || addr === undefined) return null;
      const raw = String(addr).trim().replace(/\s+/g, "");
      if (!raw) return null;
      const declared = this._ioRegistry.get(raw.toLowerCase());
      if (declared) return declared;
      const parsed = parseAddress(raw);
      return this._isValidIoAddress(parsed) ? parsed : null;
    }

    _addressIsAnalog(addr) {
      if (!addr) return false;
      if (addr.declared) return Boolean(addr.analog);
      return this._isAnalogPrefix(addr.prefix);
    }

    _isValidIoAddress(parsed) {
      if (!parsed) return false;
      if (Object.prototype.hasOwnProperty.call(this._digitalRanges, parsed.prefix)) {
        return parsed.number >= 1 && parsed.number <= this._digitalRanges[parsed.prefix];
      }
      if (Object.prototype.hasOwnProperty.call(this._analogRanges, parsed.prefix)) {
        return parsed.number >= 1 && parsed.number <= this._analogRanges[parsed.prefix];
      }
      return false;
    }

    _isAnalogPrefix(prefix) {
      return Object.prototype.hasOwnProperty.call(this._analogRanges, prefix);
    }

    _isDigitalPrefix(prefix) {
      return Object.prototype.hasOwnProperty.call(this._digitalRanges, prefix);
    }

    _initAddressMaps() {
      const digital = {};
      const analog = {};
      for (const prefix of Object.keys(this._digitalRanges)) {
        for (let i = 1; i <= this._digitalRanges[prefix]; i++) digital[prefix + i] = false;
      }
      for (const prefix of Object.keys(this._analogRanges)) {
        for (let i = 1; i <= this._analogRanges[prefix]; i++) analog[prefix + i] = 0;
      }
      for (const entry of this._ioRegistry.values()) {
        if (entry.analog) analog[entry.text] = analog[entry.text] === undefined ? 0 : analog[entry.text];
        else digital[entry.text] = digital[entry.text] === undefined ? false : digital[entry.text];
      }
      this.digital = digital;
      this.analog = analog;
    }

    _initRuntime() {
      this._initAddressMaps();
      this._cachedSnapshot = null;
      this._hookPatch = null;
      this.blockStates = {};
      this.blockOutputs = {};
      this.manualOverrides = {};
      this.runtimeWarnings = [];
      this.scanCount = 0;
      this.simTimeMs = 0;
      for (const block of this.blocks) {
        this.blockStates[block.id] = this._initialBlockState(block);
        this.blockOutputs[block.id] = this._initialBlockOutput(block);
      }
    }

    _initialBlockState(block) {
      const op = block.opcode;
      let state;
      if (op === "TON" || op === "TOF" || op === "TON/TOF" || op === "TONR" || op === "TP" || op === "WIPE" ||
          op === "APULSE" || op === "SPULSE" || op === "PULSEGEN" || op === "OFF_DELAY_PREWARN") {
        state = { etMs: 0, q: false, prevIn: false, phase: "idle", active: false };
      } else if (op === "CTU" || op === "CTD" || op === "CTUD") {
        const start = Math.round(getNumberParam(block, ["start", "start_value", "startValue", "initial"], 0));
        state = { count: start, q: false, prevCnt: false, prevCu: false, prevCd: false, prevInput: false };
      } else if (op === "RS" || op === "SR" || op === "PULSE") {
        state = { q: false, prevIn: false };
      } else if (op === "AND_EDGE" || op === "NAND_EDGE" || op === "R_TRIG" || op === "F_TRIG") {
        state = { q: false, prevIn: false };
      } else if (op === "ATHR") {
        state = { q: false, prevIn: false, etMs: 0 };
      } else if (op === "MOVE") {
        state = { value: 0, q: false };
      } else {
        state = { q: false };
      }
      if (block.initialState && typeof block.initialState === "object") {
        Object.assign(state, cloneValue(block.initialState));
      }
      return state;
    }

    _initialBlockOutput(block) {
      if (block.unsupported) return false;
      const op = block.opcode;
      if (op === "POWER_RAIL" || op === "HI") return true;
      if (op === "LO") return false;
      if (op === "AMPLIFIER" || op === "AMUX" || op === "AMATH" || op === "MOVE" || op === "AM" || op === "AQ" || op === "AI" || op === "ANALOG_CONTACT" || op === "ANALOG_COIL") return 0;
      if (op === "I" || op === "Q" || op === "M") {
        const addr = this._addressOfBlock(block);
        if (addr && this._isAnalogPrefix(addr.prefix)) return asNumber(this.analog[addr.text], 0);
        return false;
      }
      const opAddr = parseAddress(op);
      if (opAddr && this._isAnalogPrefix(opAddr.prefix)) return 0;
      return false;
    }

    _addressOfBlock(block) {
      if (block.opcode === "SINK") return null;
      const paramAddr = getParam(block, ["address", "addr", "operand", "io_address", "ioAddress"], "");
      const op = block.opcode;
      const nameFirstOps = op === "CONTACT" || op === "NC_CONTACT" || op === "ANALOG_CONTACT" ||
        op === "COIL" || op === "SET_COIL" || op === "RESET_COIL" || op === "ANALOG_COIL";
      const ioOps = op === "I" || op === "Q" || op === "M" || op === "AI" || op === "AQ" || op === "AM";
      const candidates = nameFirstOps
        ? [paramAddr, block.name, block.id, block.opcode]
        : ioOps
          ? [paramAddr, block.id, block.name, block.opcode]
          : [paramAddr, block.id, block.opcode];
      for (const candidate of candidates) {
        const resolved = this._resolveIoAddress(candidate);
        if (resolved) return resolved;
      }
      return null;
    }

    _isAddressInput(op) {
      if (op === "I" || op === "AI" || op === "HI" || op === "LO" || op === "POWER_RAIL") return true;
      const declared = this._resolveIoAddress(op);
      if (declared && declared.declared) {
        return declared.kind === "digitalInput" || declared.kind === "analogInput";
      }
      const parsed = parseAddress(op);
      if (!parsed) return false;
      return parsed.prefix === "I" || parsed.prefix === "AI" ||
        this._digitalInputPrefixes.has(parsed.prefix) || this._analogInputPrefixes.has(parsed.prefix);
    }

    _isAddressOutput(op) {
      if (op === "Q" || op === "AQ" || op === "M" || op === "AM" ||
          op === "COIL" || op === "SET_COIL" || op === "RESET_COIL" || op === "ANALOG_COIL") return true;
      const declared = this._resolveIoAddress(op);
      if (declared && declared.declared) {
        return declared.kind === "digitalOutput" || declared.kind === "analogOutput" || declared.kind === "digitalMarker";
      }
      const parsed = parseAddress(op);
      if (!parsed) return false;
      return parsed.prefix === "Q" || parsed.prefix === "AQ" || parsed.prefix === "M" || parsed.prefix === "AM" ||
        this._digitalOutputPrefixes.has(parsed.prefix) || this._analogOutputPrefixes.has(parsed.prefix);
    }

    loadIR(ir) {
      const program = ir && typeof ir === "object" ? ir : {};
      this._configureAddressRanges(program.io || null);
      const result = {
        program: {
          name: String(program.name || ""),
          kind: String(program.kind || "program"),
          hardware: String(program.hardware || (program.meta && program.meta.hardware) || ""),
          blocks: [],
          connections: [],
          source: program
        },
        blocks: [],
        connections: []
      };
      this.hardware = result.program.hardware;
      const rawNodes = Array.isArray(program.nodes) ? program.nodes : [];
      const exactIdMap = new Map();
      const sourceIdMap = new Map();
      for (let index = 0; index < rawNodes.length; index++) {
        const raw = rawNodes[index];
        if (!raw || typeof raw !== "object") continue;
        const rawId = raw.id !== undefined && raw.id !== null && raw.id !== "" ? String(raw.id) : "N" + String(index + 1).padStart(3, "0");
        const id = rawId;
        exactIdMap.set(rawId.toLowerCase(), id);
        if (raw.sourceId !== undefined && raw.sourceId !== null) {
          const sourceKey = String(raw.sourceId).toLowerCase();
          // A sourceId shared by multiple lowered nodes is ambiguous; mark it
          // null so it can never hijack edges belonging to an exact node id.
          if (sourceIdMap.has(sourceKey) && sourceIdMap.get(sourceKey) !== id) {
            sourceIdMap.set(sourceKey, null);
          } else if (!sourceIdMap.has(sourceKey)) {
            sourceIdMap.set(sourceKey, id);
          }
        }
        const op = normalizeOpcode(raw.op !== undefined ? raw.op : (raw.opcode !== undefined ? raw.opcode : raw.kind));
        const params = raw.params && typeof raw.params === "object" ? cloneValue(raw.params) : {};
        result.blocks.push({
          id,
          key: id.toLowerCase(),
          sourceId: raw.sourceId !== undefined && raw.sourceId !== null ? String(raw.sourceId) : rawId,
          kind: raw.kind !== undefined && raw.kind !== null ? String(raw.kind) : "",
          opcode: op,
          name: raw.name !== undefined && raw.name !== null ? String(raw.name) : (params.name !== undefined ? String(params.name) : ""),
          comment: raw.comment !== undefined && raw.comment !== null ? String(raw.comment) : "",
          params,
          inputs: raw.inputs !== undefined ? cloneValue(raw.inputs) : [],
          initialState: raw.initialState && typeof raw.initialState === "object" ? cloneValue(raw.initialState) : null,
          unsupported: raw.unsupported === true,
          index: result.blocks.length
        });
      }
      const resolveNodeId = (value) => {
        if (value === undefined || value === null) return "";
        const raw = String(value).trim();
        if (!raw) return "";
        const key = raw.toLowerCase();
        const exact = exactIdMap.get(key);
        if (exact) return exact;
        const bySource = sourceIdMap.get(key);
        return bySource || raw;
      };
      const rawEdges = Array.isArray(program.edges) ? program.edges : [];
      for (let index = 0; index < rawEdges.length; index++) {
        const edge = rawEdges[index];
        if (!edge || typeof edge !== "object") continue;
        const rawFrom = edge.from !== undefined ? edge.from : (edge.source !== undefined ? edge.source : edge.source_block);
        const rawTo = edge.to !== undefined ? edge.to : (edge.target !== undefined ? edge.target : edge.target_block);
        const from = resolveNodeId(rawFrom);
        const to = resolveNodeId(rawTo);
        if (!from || !to) continue;
        result.connections.push({
          id: edge.id !== undefined && edge.id !== null ? String(edge.id) : "E" + index,
          source_block: from,
          source_pin: String(edge.sourcePin !== undefined ? edge.sourcePin : (edge.source_pin !== undefined ? edge.source_pin : "")),
          target_block: to,
          target_pin: String(edge.pin !== undefined ? edge.pin : (edge.target_pin !== undefined ? edge.target_pin : "")),
          negate: Boolean(edge.inverted !== undefined ? edge.inverted : (edge.negate !== undefined ? edge.negate : edge.invert)),
          is_cut: Boolean(edge.visualCut !== undefined ? edge.visualCut : (edge.isCut !== undefined ? edge.isCut : edge.is_cut)),
          kind: String(edge.kind || "wire"),
          index: result.connections.length
        });
      }
      result.program.blocks = result.blocks;
      result.program.connections = result.connections;
      this.program = result.program;
      this.blocks = result.blocks;
      this.connections = result.connections;
      this.postScanHook = typeof program.postScanHook === "function" ? program.postScanHook : null;
      this.irIo = program.io && typeof program.io === "object" ? program.io : null;
      const divZero = asNumber(program.divZeroValue, 0);
      this.divZeroValue = Number.isFinite(divZero) ? divZero : 0;
      this.blocksByKey = new Map(this.blocks.map((b) => [b.key, b]));
      this.incomingByKey = new Map();
      for (const block of this.blocks) this.incomingByKey.set(block.key, []);
      for (const edge of result.connections) {
        const target = this.blocksByKey.get(String(edge.target_block || "").toLowerCase());
        if (!target) continue;
        const key = target.key;
        if (!this.incomingByKey.has(key)) this.incomingByKey.set(key, []);
        this.incomingByKey.get(key).push(edge);
      }
      this.unsupportedBlocks = [];
      this.loadWarnings = [];
      for (const block of this.blocks) {
        block.unsupported = block.unsupported || !this._isSupportedOpcode(block.opcode);
        if (block.unsupported) {
          this.unsupportedBlocks.push(block.id);
          this.loadWarnings.push(
            "Unsupported block " + block.id + " (" + (block.opcode || "unknown") +
            "): hardware-only or unrecognized; use setManualOverride to drive downstream logic."
          );
        }
      }
      this.scanOrder = this._buildScanOrder();
      this._discoverIO();
      this._initRuntime();
      this._rebuildSnapshotCache();
      return this;
    }

    _isSupportedOpcode(opcode) {
      if (SUPPORTED_OPCODES.has(opcode)) return true;
      const declared = this._resolveIoAddress(opcode);
      if (declared && declared.declared) return true;
      const parsed = parseAddress(opcode);
      return Boolean(parsed && this._isValidIoAddress(parsed));
    }

    _buildScanOrder() {
      const n = this.blocks.length;
      const indexByKey = new Map(this.blocks.map((b, i) => [b.key, i]));
      const indeg = new Array(n).fill(0);
      const outgoing = Array.from({ length: n }, () => []);
      const seenDeps = new Set();
      const addDep = (sourceIndex, targetIndex) => {
        if (sourceIndex === undefined || targetIndex === undefined || sourceIndex === targetIndex) return;
        const key = sourceIndex + "->" + targetIndex;
        if (seenDeps.has(key)) return;
        seenDeps.add(key);
        outgoing[sourceIndex].push(targetIndex);
        indeg[targetIndex]++;
      };
      for (const edge of this.program.connections || []) {
        const sIdx = indexByKey.get(String(edge.source_block || "").toLowerCase());
        const tIdx = indexByKey.get(String(edge.target_block || "").toLowerCase());
        addDep(sIdx, tIdx);
      }

      // Implicit dependencies from block-reference parameters (on/off/v1..v4/[Bxxx]).
      for (let i = 0; i < n; i++) {
        const block = this.blocks[i];
        const params = block.params && typeof block.params === "object" ? block.params : {};
        const refCandidates = [];
        for (const key of ["on", "off", "v1", "v2", "v3", "v4"]) {
          if (Object.prototype.hasOwnProperty.call(params, key)) refCandidates.push(params[key]);
        }
        for (const key of Object.keys(params)) {
          const value = params[key];
          if (typeof value === "string") {
            const bracketRefs = value.match(/\[([A-Za-z][A-Za-z0-9_]*)\]/g) || [];
            for (const ref of bracketRefs) refCandidates.push(ref.slice(1, -1));
          }
        }
        for (const candidate of refCandidates) {
          if (typeof candidate !== "string") continue;
          const refBlock = this._findBlock(candidate.trim());
          if (refBlock) addDep(indexByKey.get(refBlock.key), i);
        }
      }

      // Prior ladder writers feed later contacts reading the same operand.
      const writerAddresses = new Map();
      for (let i = 0; i < n; i++) {
        const block = this.blocks[i];
        const op = block.opcode;
        if (op !== "COIL" && op !== "SET_COIL" && op !== "RESET_COIL" && op !== "ANALOG_COIL" &&
            op !== "Q" && op !== "M" && !this._isAddressOutput(op)) continue;
        const addr = this._addressOfBlock(block);
        if (!addr) continue;
        if (!writerAddresses.has(addr.text)) writerAddresses.set(addr.text, []);
        writerAddresses.get(addr.text).push(i);
      }
      for (let i = 0; i < n; i++) {
        const block = this.blocks[i];
        const op = block.opcode;
        if (op !== "CONTACT" && op !== "NC_CONTACT" && op !== "ANALOG_CONTACT") continue;
        const operand = this._resolveContactOperand(block);
        if (!operand || operand.kind !== "address") continue;
        for (const writerIndex of writerAddresses.get(operand.parsed.text) || []) {
          if (writerIndex < i) addDep(writerIndex, i);
        }
      }

      const isStatefulSource = (index) => {
        const block = this.blocks[index];
        const op = block.opcode;
        if (op === "RS" || op === "SR" || op === "PULSE" || op === "TON" || op === "TOF" || op === "TON/TOF" ||
            op === "TONR" || op === "TP" || op === "WIPE" || op === "APULSE" || op === "SPULSE" ||
            op === "PULSEGEN" || op === "OFF_DELAY_PREWARN" || op === "CTU" || op === "CTD" || op === "CTUD" ||
            op === "Q" || op === "M" || op === "COIL" || op === "SET_COIL" || op === "RESET_COIL") return true;
        const addr = this._addressOfBlock(block);
        return Boolean(addr && this._isAddressOutput(op));
      };
      const remaining = new Set();
      for (let i = 0; i < n; i++) remaining.add(i);
      const order = [];
      while (remaining.size > 0) {
        let chosen = -1;
        for (let i = 0; i < n; i++) {
          if (remaining.has(i) && indeg[i] <= 0) { chosen = i; break; }
        }
        if (chosen < 0) {
          // Prefer breaking feedback arriving from a stateful/memory boundary so
          // combinational readers run first and consume the previous scan state.
          let bestScore = null;
          for (let i = 0; i < n; i++) {
            if (!remaining.has(i)) continue;
            let hasStatefulPred = false;
            for (let j = 0; j < n; j++) {
              if (!remaining.has(j) || j === i) continue;
              if (outgoing[j].indexOf(i) !== -1 && isStatefulSource(j)) { hasStatefulPred = true; break; }
            }
            const score = [indeg[i], hasStatefulPred ? 0 : 1, i];
            if (bestScore === null || score[0] < bestScore[0] ||
                (score[0] === bestScore[0] && score[1] < bestScore[1]) ||
                (score[0] === bestScore[0] && score[1] === bestScore[1] && score[2] < bestScore[2])) {
              bestScore = score;
              chosen = i;
            }
          }
          if (chosen >= 0 && indeg[chosen] > 0) indeg[chosen]--;
        }
        if (chosen < 0) break;
        remaining.delete(chosen);
        order.push(this.blocks[chosen].id);
        for (const target of outgoing[chosen]) {
          if (remaining.has(target)) indeg[target]--;
        }
      }
      return order;
    }

    _discoverIO() {
      const inputs = new Set();
      const outputs = new Set();
      const analogs = new Set();
      const digitalInputs = new Set();
      const digitalOutputs = new Set();
      const analogInputs = new Set();
      const analogOutputs = new Set();
      const unwiredMarkers = new Set();
      const entryBlocks = [];
      const add = (addr) => {
        const resolved = this._resolveIoAddress(addr);
        if (!resolved) return;
        if (resolved.declared) {
          if (resolved.kind === "digitalInput") {
            digitalInputs.add(resolved.text);
            inputs.add(resolved.text);
          } else if (resolved.kind === "digitalOutput") {
            digitalOutputs.add(resolved.text);
            outputs.add(resolved.text);
          } else if (resolved.kind === "analogInput") {
            analogInputs.add(resolved.text);
            analogs.add(resolved.text);
          } else if (resolved.kind === "analogOutput") {
            analogOutputs.add(resolved.text);
            analogs.add(resolved.text);
          }
          return;
        }
        const parsed = resolved;
        if (parsed.prefix === "I" || this._digitalInputPrefixes.has(parsed.prefix)) {
          digitalInputs.add(parsed.text);
          inputs.add(parsed.text);
        } else if (parsed.prefix === "Q" || this._digitalOutputPrefixes.has(parsed.prefix)) {
          digitalOutputs.add(parsed.text);
          outputs.add(parsed.text);
        } else if (parsed.prefix === "AI" || this._analogInputPrefixes.has(parsed.prefix)) {
          analogInputs.add(parsed.text);
          analogs.add(parsed.text);
        } else if (parsed.prefix === "AQ" || this._analogOutputPrefixes.has(parsed.prefix)) {
          analogOutputs.add(parsed.text);
          analogs.add(parsed.text);
        } else if (parsed.prefix === "AM" || this._analogMarkerPrefixes.has(parsed.prefix)) {
          analogs.add(parsed.text);
        }
      };
      for (const block of this.blocks) {
        const op = block.opcode;
        const addr = this._addressOfBlock(block);
        if (addr) {
          if (op === "I" || op === "AI" || op === "Q" || op === "AQ" || op === "M" || op === "AM" ||
              op === "CONTACT" || op === "NC_CONTACT" || op === "ANALOG_CONTACT" || op === "COIL" ||
              op === "SET_COIL" || op === "RESET_COIL" || op === "ANALOG_COIL" ||
              addr.declared || parseAddress(op) || block.id.toUpperCase().match(ADDRESS_RE)) {
            add(addr.text);
          }
          const incoming = this.incomingByKey.get(block.key) || [];
          const isMarkerAddr = addr.declared ? addr.kind === "digitalMarker" :
            (addr.prefix === "M" || this._digitalMarkerPrefixes.has(addr.prefix));
          if (isMarkerAddr && incoming.length === 0 && (op === "M" || addr.declared || parseAddress(op))) {
            unwiredMarkers.add(addr.text);
          }
        }
        const opAddr = parseAddress(op);
        if (this._isValidIoAddress(opAddr) && (opAddr.prefix === "Q" || opAddr.prefix === "AQ" || this._digitalOutputPrefixes.has(opAddr.prefix) || this._analogOutputPrefixes.has(opAddr.prefix))) {
          add(opAddr.text);
        }
        const incoming = this.incomingByKey.get(block.key) || [];
        if (incoming.length === 0 && !block.unsupported && !addr &&
            op !== "POWER_RAIL" && op !== "HI" && op !== "LO" && op !== "MSG" && op !== "SINK") {
          entryBlocks.push(block.id);
        }
      }
      for (const edge of this.program.connections || []) {
        add(edge.source_block);
        add(edge.target_block);
      }
      if (this.irIo) {
        for (const addr of Array.isArray(this.irIo.digitalInputs) ? this.irIo.digitalInputs : []) add(addr);
        for (const addr of Array.isArray(this.irIo.digitalOutputs) ? this.irIo.digitalOutputs : []) add(addr);
        for (const addr of Array.isArray(this.irIo.analogInputs) ? this.irIo.analogInputs : []) add(addr);
        for (const addr of Array.isArray(this.irIo.analogOutputs) ? this.irIo.analogOutputs : []) add(addr);
        for (const addr of Array.isArray(this.irIo.markers) ? this.irIo.markers : []) {
          const resolved = this._resolveIoAddress(addr);
          if (resolved) unwiredMarkers.add(resolved.text);
        }
      }
      const sortAddr = (a, b) => {
        const pa = parseAddress(a);
        const pb = parseAddress(b);
        if (!pa || !pb) return a.localeCompare(b);
        if (pa.prefix !== pb.prefix) return pa.prefix.localeCompare(pb.prefix);
        return pa.number - pb.number;
      };
      this.digitalInputs = Array.from(digitalInputs).sort(sortAddr);
      this.digitalOutputs = Array.from(digitalOutputs).sort(sortAddr);
      this.analogInputs = Array.from(analogInputs).sort(sortAddr);
      this.analogOutputs = Array.from(analogOutputs).sort(sortAddr);
      this.unwiredMarkers = Array.from(unwiredMarkers).sort(sortAddr);
      this.entryBlocks = entryBlocks;
      this.inputs = Array.from(inputs).sort(sortAddr);
      this.outputs = Array.from(outputs).sort(sortAddr);
      this.analogs = Array.from(analogs).sort(sortAddr);
    }

    get warnings() {
      return this.loadWarnings.concat(this.runtimeWarnings);
    }

    reset() {
      this._initRuntime();
      this._rebuildSnapshotCache();
      return this;
    }

    setInput(addr, value) {
      const resolved = this._resolveIoAddress(addr);
      if (!resolved) throw new TypeError("Unknown input address: " + addr);
      if (this._addressIsAnalog(resolved)) {
        const num = asNumber(value, 0);
        this.analog[resolved.text] = Number.isFinite(num) ? num : 0;
      } else {
        this.digital[resolved.text] = asBool(value);
      }
      const block = this.blocks.find((b) => {
        const a = this._addressOfBlock(b);
        return a && a.text === resolved.text && (this._isAddressInput(b.opcode) || b.id.toUpperCase() === resolved.text);
      });
      if (block) {
        this.blockOutputs[block.id] = this._addressIsAnalog(resolved)
          ? this.analog[resolved.text]
          : this.digital[resolved.text];
      }
      this._rebuildSnapshotCache();
      return this;
    }

    setManualOverride(blockId, value) {
      const block = this._findBlock(blockId);
      const key = block ? block.id : String(blockId);
      this.manualOverrides[key] = value;
      this.blockOutputs[key] = value;
      this._rebuildSnapshotCache();
      return this;
    }

    clearManualOverride(blockId) {
      const block = this._findBlock(blockId);
      const key = block ? block.id : String(blockId);
      delete this.manualOverrides[key];
      if (block) {
        this.blockOutputs[key] = this._initialBlockOutput(block);
      } else {
        delete this.blockOutputs[key];
      }
      this._rebuildSnapshotCache();
      return this;
    }

    _findBlock(blockId) {
      if (blockId === null || blockId === undefined) return null;
      return this.blocksByKey.get(String(blockId).trim().toLowerCase()) || null;
    }

    _resolveSource(sourceId, sourcePin) {
      const block = this._findBlock(sourceId);
      if (block) {
        const pin = normKey(sourcePin);
        if (pin) {
          const st = this.blockStates[block.id] || {};
          if (pin === "ET" || pin === "ACC") {
            if (typeof st.etMs === "number") return st.etMs;
          } else if (pin === "TT") {
            return Boolean(st.active || (typeof st.etMs === "number" && st.etMs > 0 && !st.q));
          } else if (pin === "CV") {
            if (typeof st.count === "number") return st.count;
          } else if (pin === "QD") {
            if (typeof st.count === "number") return st.count <= 0;
          }
          // Q, DN, QU and unknown structured pins fall through to the block output.
        }
        const out = this.blockOutputs[block.id];
        if (out !== undefined) return out;
        const state = this.blockStates[block.id];
        if (state && state.q !== undefined) return state.q;
        return this._isAnalogOpcode(block.opcode) ? 0 : false;
      }
      const resolved = this._resolveIoAddress(sourceId);
      if (resolved) {
        if (Object.prototype.hasOwnProperty.call(this.digital, resolved.text)) return this.digital[resolved.text];
        if (Object.prototype.hasOwnProperty.call(this.analog, resolved.text)) return this.analog[resolved.text];
      }
      return false;
    }

    _resolveEdges(block) {
      const edges = this.incomingByKey.get(block.key) || [];
      return edges.map((edge) => {
        let value = this._resolveSource(edge.source_block, edge.source_pin);
        if (edge.negate) {
          if (typeof value === "number") value = value === 0 ? 1 : 0;
          else value = !asBool(value);
        }
        return { edge, value };
      });
    }

    _buildPins(block, resolved) {
      const op = block.opcode;
      const aliases = PIN_ALIASES[op] || {};
      const defaults = PIN_DEFAULTS[op] || [];
      const byPin = {};
      const ordered = [];
      resolved.forEach((item, idx) => {
        const rawPin = normKey(item.edge.target_pin);
        let pin;
        if (/^\d+$/.test(rawPin)) {
          const pi = Number(rawPin);
          pin = defaults[pi] || ("IN" + (pi + 1));
        } else if (rawPin) {
          pin = aliases[rawPin] || rawPin;
        } else {
          pin = defaults[idx] || ("IN" + (idx + 1));
        }
        byPin[pin] = item.value;
        ordered.push({ pin, rawPin, value: item.value, idx });
      });
      return { byPin, ordered, resolved };
    }

    _gateValues(block, resolved) {
      const numericPinned = resolved.some((item) => /^\d+$/.test(normKey(item.edge.target_pin)));
      const items = resolved.map((item, idx) => ({
        idx,
        value: item.value,
        pin: normKey(item.edge.target_pin)
      }));
      if (numericPinned) {
        items.sort((a, b) => {
          const an = /^\d+$/.test(a.pin) ? Number(a.pin) : LARGE_SORT_INDEX;
          const bn = /^\d+$/.test(b.pin) ? Number(b.pin) : LARGE_SORT_INDEX;
          return an === bn ? a.idx - b.idx : an - bn;
        });
      }
      return items.map((it) => asBool(it.value));
    }

    _pinValue(pins, names, fallback) {
      for (const name of names) {
        const key = normKey(name);
        if (Object.prototype.hasOwnProperty.call(pins.byPin, key)) return pins.byPin[key];
      }
      return fallback;
    }

    _hasPin(pins, names) {
      for (const name of names) {
        if (Object.prototype.hasOwnProperty.call(pins.byPin, normKey(name))) return true;
      }
      return false;
    }

    _isAnalogOpcode(op) {
      return op === "AMPLIFIER" || op === "AMUX" || op === "AMATH" || op === "AI" || op === "AQ" || op === "AM" ||
        op === "ANALOG_CONTACT" || op === "ANALOG_COIL";
    }

    _resolveNumericOrRef(rawValue, fallback) {
      const fb = fallback === undefined ? 0 : fallback;
      if (rawValue === null || rawValue === undefined || rawValue === "") return fb;
      if (typeof rawValue === "number") return Number.isFinite(rawValue) ? rawValue : fb;
      if (typeof rawValue === "boolean") return rawValue ? 1 : 0;
      if (typeof rawValue === "string") {
        const s = rawValue.trim();
        if (!s) return fb;
        const n = Number(s);
        if (Number.isFinite(n)) return n;
        const refBlock = this._findBlock(s);
        if (refBlock) {
          const st = this.blockStates[refBlock.id];
          if (st && typeof st.count === "number" && (refBlock.opcode === "CTUD" || refBlock.opcode === "CTU" || refBlock.opcode === "CTD")) {
            return st.count;
          }
          return asNumber(this.blockOutputs[refBlock.id], fb);
        }
        const resolved = this._resolveIoAddress(s);
        if (resolved) {
          if (Object.prototype.hasOwnProperty.call(this.analog, resolved.text)) return asNumber(this.analog[resolved.text], fb);
          if (Object.prototype.hasOwnProperty.call(this.digital, resolved.text)) return this.digital[resolved.text] ? 1 : 0;
        }
      }
      return fb;
    }

    step(dtMs) {
      const dt = dtMs === undefined ? 50 : dtMs;
      if (typeof dt !== "number" || !Number.isFinite(dt) || dt <= 0) {
        throw new RangeError("step(dtMs) requires a finite positive number of milliseconds");
      }
      this.simTimeMs += dt;
      this.scanCount++;
      for (const id of this.scanOrder) {
        const block = this.blocksByKey.get(String(id).toLowerCase());
        if (!block) continue;
        if (!this.blockStates[block.id]) this.blockStates[block.id] = this._initialBlockState(block);
        const state = this.blockStates[block.id];
        let output = this._evaluateBlock(block, state, dt);
        if (Object.prototype.hasOwnProperty.call(state, "q")) {
          state.q = typeof output === "number" ? output !== 0 : asBool(output);
        }
        if (Object.prototype.hasOwnProperty.call(this.manualOverrides, block.id)) {
          output = this.manualOverrides[block.id];
          if (Object.prototype.hasOwnProperty.call(state, "q")) state.q = typeof output === "number" ? output !== 0 : asBool(output);
        }
        this.blockOutputs[block.id] = output;
        this._syncAddressBlock(block, output);
      }
      this._rebuildSnapshotCache();
      return this.getSnapshot();
    }

    _evaluateBlock(block, state, dtMs) {
      const op = block.opcode;
      if (block.unsupported) {
        if (Object.prototype.hasOwnProperty.call(state, "q")) state.q = false;
        return false;
      }
      if (op === "AND") return this._evalAnd(block, false);
      if (op === "NAND") return this._evalAnd(block, true);
      if (op === "AND_EDGE") return this._evalAndEdge(block, state, false);
      if (op === "NAND_EDGE") return this._evalAndEdge(block, state, true);
      if (op === "OR" || op === "NOR") return this._evalOr(block, op === "NOR");
      if (op === "XOR") return this._evalXor(block);
      if (op === "NOT") return this._evalNot(block);
      if (op === "RS" || op === "SR") return this._evalLatch(block, state, op === "SR");
      if (op === "PULSE") return this._evalPulseRelay(block, state);
      if (op === "WIPE") return this._evalTimer(block, state, dtMs, "WIPE");
      if (op === "OFF_DELAY_PREWARN") return this._evalOffDelayPrewarn(block, state, dtMs);
      if (op === "R_TRIG" || op === "F_TRIG") return this._evalTrigger(block, state, op === "F_TRIG");
      if (op === "TON" || op === "TOF" || op === "TON/TOF" || op === "TONR" || op === "TP" ||
          op === "APULSE" || op === "SPULSE" || op === "PULSEGEN") {
        return this._evalTimer(block, state, dtMs, op);
      }
      if (op === "CTU" || op === "CTD" || op === "CTUD") return this._evalCounter(block, state, op);
      if (op === "AMPLIFIER") return this._evalAmplifier(block);
      if (op === "ACMP") return this._evalComparator(block, state);
      if (op === "ATHR") return this._evalThreshold(block, state);
      if (op === "AMUX") return this._evalMux(block);
      if (op === "AMATH") return this._evalMath(block);
      if (op === "MOVE") return this._evalMove(block, state);
      if (op === "SINK") return this._evalSink(block);
      if (op === "MSG") return this._evalMessage(block);
      if (op === "HI" || op === "POWER_RAIL") return true;
      if (op === "LO") return false;
      if (op === "CONTACT" || op === "NC_CONTACT" ||
          op === "COIL" || op === "ANALOG_COIL" || op === "ANALOG_CONTACT") {
        return this._evalGenericIO(block, op);
      }
      if (op === "SET_COIL" || op === "RESET_COIL") {
        return this._evalSetResetCoil(block, state, op);
      }
      if (op === "I" || op === "Q" || op === "M" || op === "AI" || op === "AQ" || op === "AM" ||
          parseAddress(op) || this._resolveIoAddress(op)) {
        return this._evalAddressBlock(block, op);
      }
      return this._evalGenericIO(block, op);
    }

    _evalAnd(block, negate) {
      const vals = this._gateValues(block, this._resolveEdges(block));
      let out;
      if (vals.length === 0) out = false;
      else out = vals.every((v) => v);
      return negate ? !out : out;
    }

    _evalAndEdge(block, state, negate) {
      const andVal = this._evalAnd(block, false);
      const current = negate ? !andVal : andVal;
      const previous = Boolean(state.prevIn);
      const out = current && !previous;
      state.prevIn = current;
      state.q = out;
      return out;
    }

    _evalOr(block, negate) {
      const vals = this._gateValues(block, this._resolveEdges(block));
      const out = vals.some((v) => v);
      return negate ? !out : out;
    }

    _evalXor(block) {
      const vals = this._gateValues(block, this._resolveEdges(block));
      let parity = false;
      for (const v of vals) if (v) parity = !parity;
      return parity;
    }

    _evalNot(block) {
      const vals = this._gateValues(block, this._resolveEdges(block));
      return vals.length === 0 ? true : !vals[0];
    }

    _evalLatch(block, state, setDominant) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const set = asBool(this._pinValue(pins, ["S", "SET"], false));
      const reset = asBool(this._pinValue(pins, ["R", "RESET", "R1"], false));
      let q = Boolean(state.q);
      if (setDominant) {
        if (set) q = true;
        else if (reset) q = false;
      } else {
        if (reset) q = false;
        else if (set) q = true;
      }
      state.q = q;
      return q;
    }

    _evalPulseRelay(block, state) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const trig = asBool(this._pinValue(pins, ["IN", "TRG", "CLK"], false));
      const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
      let q = Boolean(state.q);
      if (reset) q = false;
      else if (trig && !state.prevIn) q = !q;
      state.prevIn = trig;
      state.q = q;
      return q;
    }

    _evalTrigger(block, state, falling) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const input = asBool(this._pinValue(pins, ["IN", "CLK", "TRG"], false));
      const prev = Boolean(state.prevIn);
      const out = falling ? (prev && !input) : (input && !prev);
      state.prevIn = input;
      state.q = out;
      return out;
    }

    _evalOffDelayPrewarn(block, state, dtMs) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const input = asBool(this._pinValue(pins, ["IN", "TRG", "TRIG", "EN"], false));
      const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
      const total = getTimeParam(block, ["time", "delay", "duration", "pt", "T"], 0);
      const warnLead = getTimeParam(block, ["warn_at", "warnAt", "prewarn", "prewarn_at", "prewarning", "warning_at"], 0);
      const warnLength = getTimeParam(block, ["warn_time", "warnTime", "prewarn_time", "prewarnTime", "prewarning_time", "warning_time", "blink_time"], 0);
      const hasPrewarn = warnLead > 0 && warnLead < total && warnLength > 0;
      let q = Boolean(state.q);
      let active = Boolean(state.active) || q;
      let et = asNumber(state.etMs, 0);
      let warning = false;
      if (reset) {
        active = false;
        q = false;
        et = 0;
      } else if (input) {
        active = true;
        q = true;
        et = 0;
      } else if (active) {
        et += dtMs;
        if (et >= total) {
          active = false;
          q = false;
          et = 0;
        } else if (hasPrewarn && et >= total - warnLead) {
          const warnEt = et - (total - warnLead);
          if (warnEt < warnLength) {
            q = false;
            warning = true;
          } else {
            q = true;
          }
        } else {
          q = true;
        }
      } else {
        active = false;
        q = false;
        et = 0;
      }
      state.prevIn = input;
      state.active = active;
      state.etMs = et;
      state.q = q;
      state.warning = warning;
      return q;
    }

    _evalTimer(block, state, dtMs, kind) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const isPulseGenerator = kind === "APULSE" || kind === "SPULSE" || kind === "PULSEGEN";
      const input = isPulseGenerator && pins.resolved.length === 0
        ? true
        : asBool(this._pinValue(pins, ["IN", "TRG", "EN"], false));
      const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
      const prevIn = Boolean(state.prevIn);
      const baseTimeRaw = getParam(block, ["time", "pt", "delay", "duration", "timeMs", "time_ms", "delayMs", "delay_ms", "T"], null);
      const baseTime = baseTimeRaw === null ? -1 : parseDurationMs(baseTimeRaw, 0);
      let time = baseTime;

      if (kind === "TON" || kind === "TOF" || kind === "TP" || kind === "TONR" || kind === "WIPE") {
        if (time < 0) time = getTimeParam(block, kind === "TOF" ? ["off", "on", "offDelay", "off_delay"] : ["on", "off", "onDelay", "on_delay"], 0);
        let q = Boolean(state.q);
        let et = asNumber(state.etMs, 0);
        if (kind === "TON") {
          if (reset || !input) { et = 0; q = false; }
          else { et = Math.min(time, et + dtMs); q = et >= time; }
          state.etMs = et; state.q = q;
        } else if (kind === "TOF") {
          if (reset) { et = 0; q = false; }
          else if (input) { et = 0; q = true; }
          else if (q) {
            et += dtMs;
            if (et >= time) { et = 0; q = false; }
          } else { et = 0; q = false; }
          state.etMs = et; state.q = q;
        } else if (kind === "TONR") {
          if (reset) { et = 0; q = false; }
          else if (!q && input) {
            et = Math.min(time, et + dtMs);
            if (et >= time) q = true;
          }
          state.etMs = et; state.q = q;
        } else if (kind === "TP" || kind === "WIPE") {
          let active = Boolean(state.active);
          if (reset) {
            active = false;
            et = 0;
            q = false;
            state.prevIn = input;
          } else {
            // Advance/expire an active pulse first so a rising edge on the
            // expiry scan can cleanly retrigger the next pulse.
            if (active) {
              et += dtMs;
              if (et >= time) {
                active = false;
                et = 0;
                q = false;
              } else {
                q = true;
              }
            }
            const rising = input && !prevIn;
            if (!active && rising) {
              if (time > 0) {
                active = true;
                et = 0;
                q = true;
              } else {
                q = false;
              }
            }
            state.prevIn = input;
          }
          state.active = active;
          state.etMs = et;
          state.q = q;
        }
        return state.q;
      }

      if (kind === "TON/TOF") {
        const onTime = getTimeParam(block, ["on", "on_time", "onTime", "onDelay", "on_delay", "ton"], baseTime >= 0 ? baseTime : 0);
        const offTime = getTimeParam(block, ["off", "off_time", "offTime", "offDelay", "off_delay", "tof"], baseTime >= 0 ? baseTime : 0);
        let q = Boolean(state.q);
        let et = asNumber(state.etMs, 0);
        let phase = state.phase || "idle";
        if (reset) {
          et = 0; q = false; phase = "idle";
        } else if (input) {
          if (phase !== "on") { phase = "on"; et = 0; }
          if (!q) {
            et = Math.min(onTime, et + dtMs);
            if (et >= onTime) q = true;
          }
        } else {
          if (q) {
            if (phase !== "off") { phase = "off"; et = 0; }
            et = Math.min(offTime, et + dtMs);
            if (et >= offTime) { q = false; et = 0; phase = "idle"; }
          } else {
            et = 0;
            phase = "on";
          }
        }
        state.etMs = et; state.q = q; state.phase = phase;
        return q;
      }

      // Pulse generators: APULSE (asynchronous), SPULSE (symmetrical), PULSEGEN (generic).
      const highRaw = getParam(block, ["h_time", "hTime", "high_time", "highTime", "high", "on", "on_time", "onTime", "ton"], null);
      const lowRaw = getParam(block, ["l_time", "lTime", "low_time", "lowTime", "low", "off", "off_time", "offTime", "toff"], null);
      let highTime = highRaw === null ? -1 : parseDurationMs(highRaw, 0);
      let lowTime = lowRaw === null ? -1 : parseDurationMs(lowRaw, 0);
      if (highTime < 0 && baseTime >= 0) highTime = baseTime;
      if (lowTime < 0) lowTime = highTime >= 0 ? highTime : (baseTime >= 0 ? baseTime : 0);
      if (highTime < 0) highTime = 0;
      let active = Boolean(state.active);
      let q = Boolean(state.q);
      let et = asNumber(state.etMs, 0);
      let phase = state.phase || "high";
      let startedNow = false;
      const period = Math.max(0, highTime + lowTime);
      if (reset) {
        active = false; q = false; et = 0; phase = "high";
      } else if (!input) {
        active = false; q = false; et = 0; phase = "high";
      } else {
        // Restart whenever enabled but inactive (including after a reset release).
        if (!active && input) {
          active = true;
          phase = "high";
          et = 0;
          q = highTime > 0;
          startedNow = true;
        }
        if (active && !startedNow) {
          et += dtMs;
          if (period > 0) {
            if (phase === "high" && et >= highTime) {
              et -= highTime;
              phase = lowTime > 0 ? "low" : "high";
            }
            if (phase === "low" && et >= lowTime) {
              et -= lowTime;
              phase = "high";
            }
            if (et >= period) et %= period;
          } else {
            et = 0;
          }
          q = phase === "high" ? (highTime > 0 && et < highTime) : false;
        }
      }
      state.active = active;
      state.etMs = et;
      state.q = q;
      state.phase = phase;
      state.prevIn = input;
      return q;
    }

    _evalCounter(block, state, kind) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
      const onValRaw = getParam(block, ["on", "on_threshold", "onThreshold", "PV", "preset", "threshold", "count"], 1);
      const on = Math.round(this._resolveNumericOrRef(onValRaw, 1));
      const offRaw = getParam(block, ["off", "off_threshold", "offThreshold"], null);
      const hasOff = offRaw !== null;
      const off = hasOff ? Math.round(this._resolveNumericOrRef(offRaw, on)) : on - 1;
      const start = Math.round(getNumberParam(block, ["start", "start_value", "startValue", "initial"], 0));
      const min = Math.round(getNumberParam(block, ["min", "min_value", "minValue"], Math.min(0, start)));
      const max = Math.round(getNumberParam(block, ["max", "max_value", "maxValue"], DEFAULT_COUNTER_MAX));
      let count = Math.round(asNumber(state.count, start));
      let q = Boolean(state.q);
      let directionDown = kind === "CTD";

      if (kind === "CTUD") {
        const dirParam = getParam(block, ["dir", "direction"], null);
        const hasDirPin = this._hasPin(pins, ["DIR"]);
        const singleClock = hasDirPin || dirParam !== null;
        if (singleClock) {
          const cnt = asBool(this._pinValue(pins, ["CU", "CNT", "TRG", "IN"], false));
          let down = false;
          if (hasDirPin) down = asBool(this._pinValue(pins, ["DIR"], false));
          else if (typeof dirParam === "string") down = /down|cd|dec/i.test(dirParam);
          else down = asBool(dirParam);
          directionDown = down;
          if (reset) {
            count = start;
            q = false;
          } else if (cnt && !state.prevCnt) {
            count = down ? Math.max(min, count - 1) : Math.min(max, count + 1);
          }
          state.prevCnt = cnt;
          state.prevCu = cnt;
          state.prevCd = asBool(this._pinValue(pins, ["CD"], false));
        } else {
          const cu = asBool(this._pinValue(pins, ["CU"], false));
          const cd = asBool(this._pinValue(pins, ["CD"], false));
          if (reset) {
            count = start;
            q = false;
          } else {
            if (cu && !state.prevCu) count = Math.min(max, count + 1);
            if (cd && !state.prevCd) count = Math.max(min, count - 1);
          }
          state.prevCu = cu;
          state.prevCd = cd;
          state.prevCnt = cu || cd;
        }
      } else {
        const cnt = asBool(this._pinValue(pins, kind === "CTD" ? ["CD", "CNT", "TRG", "IN"] : ["CU", "CNT", "TRG", "IN"], false));
        const down = kind === "CTD";
        if (reset) {
          count = start;
          q = false;
        } else if (cnt && !state.prevCnt) {
          count = down ? Math.max(min, count - 1) : Math.min(max, count + 1);
        }
        state.prevCnt = cnt;
        state.prevCu = asBool(this._pinValue(pins, ["CU"], false));
        state.prevCd = asBool(this._pinValue(pins, ["CD"], false));
      }

      if (!reset) {
        if (hasOff && on < off) {
          q = count >= on && count < off;
        } else if (!q && count >= on) {
          q = true;
        } else if (q) {
          if (hasOff && off < on ? count <= off : count < on) q = false;
        }
      }
      state.count = count;
      state.q = q;
      state.on = on;
      state.off = off;
      state.dir = directionDown ? "down" : "up";
      return q;
    }

    _evalAmplifier(block) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const hasAx = this._hasPin(pins, ["AX"]);
      let x = hasAx ? asNumber(this._pinValue(pins, ["AX"], 0), 0) : 0;
      if (!hasAx) x = getNumberParam(block, ["x", "in", "input", "value", "v1"], x);
      const gain = getNumberParam(block, ["gain", "factor", "k"], 1);
      const offset = getNumberParam(block, ["offset", "bias"], 0);
      const result = x * gain + offset;
      return Number.isFinite(result) ? result : 0;
    }

    _evalComparator(block, state) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const hasAx = this._hasPin(pins, ["AX"]);
      const hasAy = this._hasPin(pins, ["AY"]);
      let x = hasAx ? asNumber(this._pinValue(pins, ["AX"], 0), 0) : this._resolveNumericOrRef(getParam(block, ["x", "ax", "v1"], 0), 0);
      let y = hasAy ? asNumber(this._pinValue(pins, ["AY"], 0), 0) : this._resolveNumericOrRef(getParam(block, ["y", "ay", "v2"], 0), 0);
      const onRaw = getParam(block, ["on", "on_threshold", "onThreshold", "threshold"], null);
      if (!hasAy && onRaw !== null) y = this._resolveNumericOrRef(onRaw, 0);
      const offRaw = getParam(block, ["off", "off_threshold", "offThreshold"], null);
      const opRaw = String(getParam(block, ["operator", "op", "comparison"], ">=") || ">=");
      if (!hasAy && (onRaw !== null || offRaw !== null)) {
        const on = onRaw !== null ? this._resolveNumericOrRef(onRaw, 0) : this._resolveNumericOrRef(offRaw, 0);
        const off = offRaw !== null ? this._resolveNumericOrRef(offRaw, on) : on;
        let q = Boolean(state.q);
        if (q) {
          if (off < on ? x <= off : x < on) q = false;
        } else if (x >= on) q = true;
        state.q = q;
        return q;
      }
      if (hasAy && (onRaw !== null || offRaw !== null)) {
        const diff = x - y;
        const on = onRaw !== null ? this._resolveNumericOrRef(onRaw, 0) : this._resolveNumericOrRef(offRaw, 0);
        const off = offRaw !== null ? this._resolveNumericOrRef(offRaw, on) : on;
        let q = Boolean(state.q);
        if (q) {
          if (off < on ? diff <= off : diff < on) q = false;
        } else if (diff >= on) q = true;
        state.q = q;
        return q;
      }
      let result;
      if (opRaw === ">" || opRaw === "GT") result = x > y;
      else if (opRaw === "<" || opRaw === "LT") result = x < y;
      else if (opRaw === "<=" || opRaw === "LE") result = x <= y;
      else if (opRaw === "==" || opRaw === "=" || opRaw === "EQ") result = x === y;
      else if (opRaw === "!=" || opRaw === "<>" || opRaw === "NE") result = x !== y;
      else result = x >= y;
      state.q = result;
      return result;
    }

    _evalThreshold(block, state) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const hasAx = this._hasPin(pins, ["AX"]);
      const x = hasAx ? asNumber(this._pinValue(pins, ["AX"], 0), 0) : this._resolveNumericOrRef(getParam(block, ["x", "in", "input", "v1"], 0), 0);
      const onRaw = getParam(block, ["on", "on_threshold", "onThreshold", "threshold", "sp", "setpoint", "trigger"], 0);
      const offRaw = getParam(block, ["off", "off_threshold", "offThreshold"], null);
      const on = this._resolveNumericOrRef(onRaw, 0);
      const hasOff = offRaw !== null;
      const off = hasOff ? this._resolveNumericOrRef(offRaw, on) : on;
      let q = Boolean(state.q);
      if (q) {
        if (hasOff && off < on ? x <= off : x < on) q = false;
      } else if (x >= on) q = true;
      state.q = q;
      return q;
    }

    _evalMux(block) {
      const resolved = this._resolveEdges(block);
      const selectNames = new Set(["S1", "SEL1", "SELECT1"]);
      const select2Names = new Set(["S2", "SEL2", "SELECT2"]);
      const enableNames = new Set(["EN", "ENABLE"]);
      const analogInputs = [];
      let s1 = false;
      let s2 = false;
      let hasEn = false;
      let en = true;
      for (const item of resolved) {
        const raw = normKey(item.edge.target_pin);
        if (selectNames.has(raw)) s1 = asBool(item.value);
        else if (select2Names.has(raw)) s2 = asBool(item.value);
        else if (enableNames.has(raw)) { hasEn = true; en = asBool(item.value); }
        else analogInputs.push(asNumber(item.value, 0));
      }
      const pEn = getParam(block, ["enable", "en", "enabled"], null);
      if (hasEn ? !en : (pEn !== null && !asBool(pEn))) return 0;
      const pSel = getParam(block, ["select", "sel", "index"], null);
      const pS1 = getParam(block, ["s1"], null);
      const pS2 = getParam(block, ["s2"], null);
      if (pS1 !== null) s1 = asBool(pS1);
      if (pS2 !== null) s2 = asBool(pS2);
      let idx = pSel !== null ? Math.max(0, Math.round(asNumber(pSel, 0))) : (s2 ? 2 : 0) + (s1 ? 1 : 0);
      const candidates = [0, 0, 0, 0];
      for (let i = 0; i < 4; i++) {
        const fallbackRaw = getParam(block, ["v" + (i + 1)], null);
        const refBlock = typeof fallbackRaw === "string" ? this._findBlock(fallbackRaw.trim()) : null;
        if (refBlock) {
          candidates[i] = this._resolveNumericOrRef(fallbackRaw, 0);
        } else if (i < analogInputs.length) {
          candidates[i] = analogInputs[i];
        } else if (fallbackRaw !== null) {
          candidates[i] = this._resolveNumericOrRef(fallbackRaw, 0);
        }
      }
      if (idx < 0 || idx > 3) return 0;
      const result = candidates[idx];
      return Number.isFinite(result) ? result : 0;
    }

    _evalMath(block) {
      const resolved = this._resolveEdges(block);
      const pins = this._buildPins(block, resolved);
      const hasEn = this._hasPin(pins, ["EN"]);
      if (hasEn && !asBool(this._pinValue(pins, ["EN"], true))) return 0;
      const paramRefs = new Set();
      for (let i = 1; i <= 4; i++) {
        const rawV = getParam(block, ["v" + i], null);
        if (typeof rawV === "string") {
          const rb = this._findBlock(rawV.trim());
          if (rb) paramRefs.add(rb.key);
        }
      }
      const analogInputs = [];
      const explicitVars = {};
      for (const item of resolved) {
        const raw = normKey(item.edge.target_pin);
        if (raw === "EN" || raw === "ENABLE") continue;
        let explicitIndex = 0;
        if (raw === "X") explicitIndex = 1;
        else if (raw === "Y") explicitIndex = 2;
        else {
          const m = /^(?:V|IN)([1-4])$/.exec(raw);
          if (m) explicitIndex = Number(m[1]);
        }
        if (explicitIndex >= 1 && explicitIndex <= 4) {
          explicitVars[explicitIndex] = asNumber(item.value, 0);
        } else if (!paramRefs.has(String(item.edge.source_block || "").toLowerCase())) {
          analogInputs.push(asNumber(item.value, 0));
        }
      }
      const originalSlotValues = {
        v1: this._resolveNumericOrRef(getParam(block, ["v1"], 0), 0),
        v2: this._resolveNumericOrRef(getParam(block, ["v2"], 0), 0),
        v3: this._resolveNumericOrRef(getParam(block, ["v3"], 0), 0),
        v4: this._resolveNumericOrRef(getParam(block, ["v4"], 0), 0)
      };
      const vars = {
        v1: originalSlotValues.v1,
        v2: originalSlotValues.v2,
        v3: originalSlotValues.v3,
        v4: originalSlotValues.v4
      };
      const wiredSlots = new Set();
      for (let i = 1; i <= 4; i++) {
        if (Object.prototype.hasOwnProperty.call(explicitVars, i)) {
          vars["v" + i] = explicitVars[i];
          wiredSlots.add(i);
        }
      }
      let nextInputIndex = 1;
      for (let i = 0; i < analogInputs.length; i++) {
        while (nextInputIndex <= 4 && Object.prototype.hasOwnProperty.call(explicitVars, nextInputIndex)) nextInputIndex++;
        if (nextInputIndex <= 4) {
          vars["v" + nextInputIndex] = analogInputs[i];
          wiredSlots.add(nextInputIndex);
          nextInputIndex++;
        }
      }
      const formulaRaw = getParam(block, ["formula", "expression", "expr", "op", "operator", "operation"], null);
      let formula = formulaRaw === null ? "" : String(formulaRaw).trim();
      if (!formula) {
        const opRaw = getParam(block, ["op", "operator", "operation"], "+");
        formula = String(opRaw || "+");
      }
      if (/^0(?:[+\-*/]0){1,3}$/.test(formula) && (analogInputs.length > 0 || Object.keys(explicitVars).length > 0)) {
        const ops = formula.match(/[+\-*/]/g) || [];
        const parts = ["v1"];
        for (let i = 0; i < ops.length; i++) parts.push(ops[i] + "v" + (i + 2));
        formula = parts.join("");
      }
      if (wiredSlots.size > 0) {
        formula = formula.replace(
          /(^|[+\-*/(]\s*)([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?=\s*(?:$|[+\-*/)]))/g,
          (match, prefix, numText) => {
            const num = Number(numText);
            for (const slot of wiredSlots) {
              if (Number.isFinite(num) && originalSlotValues["v" + slot] === num) {
                return prefix + "v" + slot;
              }
            }
            return match;
          }
        );
      }
      if (formula.includes("[")) {
        formula = formula.replace(/\[([A-Za-z][A-Za-z0-9_]*)(?:\.[A-Za-z0-9_]+)?\]/g, (match, token) => {
          return String(this._resolveNumericOrRef(token, 0));
        });
      }
      formula = formula.replace(/\b([A-Za-z][A-Za-z0-9_]*)\b/g, (match, token) => {
        if (/^(?:v[1-4]|x|y)$/i.test(token)) return token;
        const refBlock = this._findBlock(token);
        if (refBlock) return "(" + String(this._resolveNumericOrRef(token, 0)) + ")";
        const parsed = parseAddress(token);
        if (this._isValidIoAddress(parsed)) return "(" + String(this._resolveNumericOrRef(token, 0)) + ")";
        return match;
      });
      if (formula === "+" || formula === "-" || formula === "*" || formula === "/") {
        const a = analogInputs.length > 0 ? analogInputs[0] : vars.v1;
        const b = analogInputs.length > 1 ? analogInputs[1] : vars.v2;
        if (formula === "+") return a + b;
        if (formula === "-") return a - b;
        if (formula === "*") return a * b;
        if (b === 0) return this.divZeroValue;
        return a / b;
      }
      if (/^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(formula)) return Number(formula);
      try {
        const value = evaluateMathFormula(formula, vars);
        return Number.isFinite(value) ? value : this.divZeroValue;
      } catch (err) {
        if (err && err.code === "DIV_ZERO") return this.divZeroValue;
        return 0;
      }
    }

    _evalMove(block, state) {
      const pins = this._buildPins(block, this._resolveEdges(block));
      const hasEn = this._hasPin(pins, ["EN"]);
      const en = hasEn ? asBool(this._pinValue(pins, ["EN"], true)) : true;
      if (en) {
        let value = this._pinValue(pins, ["IN", "AX", "X", "VALUE"], undefined);
        if (value === undefined) {
          const nonEnable = pins.ordered.find((item) => item.pin !== "EN");
          value = nonEnable ? nonEnable.value : 0;
        }
        state.value = value;
      }
      state.q = asBool(state.value);
      return state.value;
    }

    _evalSetResetCoil(block, state, op) {
      const resolved = this._resolveEdges(block);
      const input = resolved.length === 0 ? false : resolved.some((item) => asBool(item.value));
      state.active = input;
      if (op === "SET_COIL" && input) state.q = true;
      if (op === "RESET_COIL" && input) state.q = false;
      return state.q;
    }

    _evalMessage(block) {
      const resolved = this._resolveEdges(block);
      if (resolved.length === 0) {
        const pEnabled = getParam(block, ["enable", "enabled", "en"], null);
        return pEnabled === null ? true : asBool(pEnabled);
      }
      const pins = this._buildPins(block, resolved);
      if (this._hasPin(pins, ["EN"])) return asBool(this._pinValue(pins, ["EN"], false));
      let enabled = false;
      for (const item of resolved) if (asBool(item.value)) enabled = true;
      return enabled;
    }

    _evalAddressBlock(block, op) {
      const addr = this._addressOfBlock(block);
      const resolved = this._resolveEdges(block);
      const isAnalog = this._addressIsAnalog(addr);
      const addressText = addr ? addr.text : "";
      const opAddr = parseAddress(op);
      const declaredOp = this._resolveIoAddress(op);
      const isInput = op === "I" || op === "AI" ||
        (declaredOp && declaredOp.declared && (declaredOp.kind === "digitalInput" || declaredOp.kind === "analogInput")) ||
        (opAddr && opAddr.prefix && (opAddr.prefix === "I" || opAddr.prefix === "AI" ||
          this._digitalInputPrefixes.has(opAddr.prefix) || this._analogInputPrefixes.has(opAddr.prefix)));
      if (isInput && resolved.length === 0) {
        if (isAnalog) return asNumber(this.analog[addressText], 0);
        return asBool(this.digital[addressText]);
      }
      if (resolved.length > 0) {
        let value = resolved[0].value;
        if (!isAnalog && resolved.length > 1) {
          value = resolved.some((it) => asBool(it.value));
        }
        return isAnalog ? asNumber(value, 0) : asBool(value);
      }
      if (isAnalog) return asNumber(this.analog[addressText], 0);
      return asBool(this.digital[addressText]);
    }

    _resolveContactOperand(block) {
      const paramAddr = getParam(block, ["address", "addr", "operand", "io_address", "ioAddress"], "");
      for (const candidate of [paramAddr, block.name, block.id]) {
        if (!candidate) continue;
        const text = String(candidate).trim();
        if (!text) continue;
        const resolved = this._resolveIoAddress(text);
        if (resolved) return { kind: "address", parsed: resolved };
        const refBlock = this._findBlock(text);
        if (refBlock && refBlock.key !== block.key) return { kind: "block", block: refBlock };
      }
      return null;
    }

    _evalGenericIO(block, op) {
      const resolved = this._resolveEdges(block);
      if (op === "ANALOG_CONTACT") {
        const operand = this._resolveContactOperand(block);
        if (operand) {
          if (operand.kind === "address") {
            return this._addressIsAnalog(operand.parsed)
              ? asNumber(this.analog[operand.parsed.text], 0)
              : (asBool(this.digital[operand.parsed.text]) ? 1 : 0);
          }
          return asNumber(this.blockOutputs[operand.block.id], 0);
        }
        return resolved.length > 0 ? asNumber(resolved[0].value, 0) : 0;
      }
      if (op === "CONTACT" || op === "NC_CONTACT") {
        const operand = this._resolveContactOperand(block);
        if (operand) {
          let operandBool = false;
          if (operand.kind === "address") {
            operandBool = this._addressIsAnalog(operand.parsed)
              ? asNumber(this.analog[operand.parsed.text], 0) !== 0
              : asBool(this.digital[operand.parsed.text]);
          } else {
            operandBool = asBool(this.blockOutputs[operand.block.id]);
          }
          const contactClosed = op === "NC_CONTACT" ? !operandBool : operandBool;
          const upstreamPower = resolved.length === 0 ? true : resolved.some((it) => asBool(it.value));
          return upstreamPower && contactClosed;
        }
        const value = resolved.length > 0 ? resolved.some((it) => asBool(it.value)) : false;
        return op === "NC_CONTACT" ? !value : value;
      }
      if (op === "COIL" || op === "ANALOG_COIL") {
        if (resolved.length === 0) return op === "ANALOG_COIL" ? 0 : false;
        let value = resolved[0].value;
        if (op === "COIL" && resolved.length > 1) value = resolved.some((it) => asBool(it.value));
        return op === "ANALOG_COIL" ? asNumber(value, 0) : asBool(value);
      }
      if (resolved.length === 0) {
        const addr = this._addressOfBlock(block);
        if (addr) {
          return this._addressIsAnalog(addr) ? asNumber(this.analog[addr.text], 0) : asBool(this.digital[addr.text]);
        }
        return false;
      }
      return resolved[0].value;
    }

    _evalSink(block) {
      const resolved = this._resolveEdges(block);
      return resolved.length > 0 ? asBool(resolved[0].value) : false;
    }

    _syncAddressBlock(block, output) {
      if (block.unsupported) return;
      const op = block.opcode;
      // A sink terminates a wire without ever writing to digital/analog I/O,
      // regardless of its block name or any address-like parameter.
      if (op === "SINK") return;
      if (op === "CONTACT" || op === "NC_CONTACT" || op === "ANALOG_CONTACT" ||
          op === "I" || op === "AI") {
        return;
      }
      const opAddr = parseAddress(op);
      if (opAddr && (opAddr.prefix === "I" || opAddr.prefix === "AI" ||
          this._digitalInputPrefixes.has(opAddr.prefix) || this._analogInputPrefixes.has(opAddr.prefix))) {
        return;
      }
      const declaredOp = this._resolveIoAddress(op);
      if (declaredOp && declaredOp.declared && (declaredOp.kind === "digitalInput" || declaredOp.kind === "analogInput")) {
        return;
      }
      const addr = this._addressOfBlock(block);
      let targetAddr = null;
      if (this._isValidIoAddress(opAddr) && (opAddr.prefix === "Q" || opAddr.prefix === "AQ" || opAddr.prefix === "M" || opAddr.prefix === "AM" ||
          this._digitalOutputPrefixes.has(opAddr.prefix) || this._analogOutputPrefixes.has(opAddr.prefix))) {
        targetAddr = opAddr;
      } else if (declaredOp && declaredOp.declared &&
          (declaredOp.kind === "digitalOutput" || declaredOp.kind === "analogOutput" || declaredOp.kind === "digitalMarker")) {
        targetAddr = declaredOp;
      } else if (addr && !this._digitalInputPrefixes.has(addr.prefix) && !this._analogInputPrefixes.has(addr.prefix) &&
          addr.prefix !== "I" && addr.prefix !== "AI" &&
          !(addr.declared && (addr.kind === "digitalInput" || addr.kind === "analogInput"))) {
        targetAddr = addr;
      }
      if (!targetAddr) return;
      if (op === "SET_COIL" || op === "RESET_COIL") {
        const state = this.blockStates[block.id] || {};
        if (Boolean(state.active)) {
          this.digital[targetAddr.text] = op === "SET_COIL";
        }
        return;
      }
      if (this._addressIsAnalog(targetAddr)) {
        this.analog[targetAddr.text] = asNumber(output, 0);
      } else {
        // Standard assignments use PLC last-write-wins semantics.
        this.digital[targetAddr.text] = asBool(output);
      }
    }

    _buildSnapshot() {
      const blocks = {};
      const blockStates = {};
      for (const block of this.blocks) {
        blocks[block.id] = {
          id: block.id,
          opcode: block.opcode,
          name: block.name,
          unsupported: Boolean(block.unsupported),
          supported: !block.unsupported,
          output: cloneValue(this.blockOutputs[block.id])
        };
        const st = cloneValue(this.blockStates[block.id] || {});
        if (block.unsupported) st.unsupported = true;
        blockStates[block.id] = st;
      }
      const digital = cloneValue(this.digital);
      const analog = cloneValue(this.analog);
      const wireStates = (this.program.connections || []).map((edge) => {
        const rawValue = this._resolveSource(edge.source_block, edge.source_pin);
        let pinValue = rawValue;
        if (edge.negate) {
          pinValue = typeof rawValue === "number" ? (rawValue === 0 ? 1 : 0) : !asBool(rawValue);
        }
        const sourceEnergized = typeof rawValue === "number" ? rawValue !== 0 : asBool(rawValue);
        const energized = typeof pinValue === "number" ? pinValue !== 0 : asBool(pinValue);
        return {
          source_block: edge.source_block,
          source_pin: edge.source_pin,
          target_block: edge.target_block,
          target_pin: edge.target_pin,
          negate: Boolean(edge.negate),
          is_cut: Boolean(edge.is_cut),
          sourceEnergized,
          energized
        };
      });
      return {
        scanCount: this.scanCount,
        simTimeMs: this.simTimeMs,
        digital,
        analog,
        io: {
          digital: cloneValue(digital),
          analog: cloneValue(analog),
          analogMeta: cloneValue(this._analogMeta)
        },
        blockOutputs: cloneValue(this.blockOutputs),
        blockStates,
        blocks,
        wireStates,
        warnings: this.loadWarnings.concat(this.runtimeWarnings).slice(),
        unsupportedBlocks: this.unsupportedBlocks.slice(),
        unsupported: this.unsupportedBlocks.slice(),
        unsupportedDetails: this.unsupportedBlocks.map((id) => {
          const b = this._findBlock(id);
          return { id, opcode: b ? b.opcode : "", unsupported: true };
        }),
        manualOverrides: cloneValue(this.manualOverrides),
        inputs: this.inputs.slice(),
        outputs: this.outputs.slice(),
        analogs: this.analogs.slice(),
        digitalInputs: this.digitalInputs.slice(),
        digitalOutputs: this.digitalOutputs.slice(),
        analogInputs: this.analogInputs.slice(),
        analogOutputs: this.analogOutputs.slice(),
        unwiredMarkers: this.unwiredMarkers.slice(),
        entryBlocks: this.entryBlocks.slice()
      };
    }

    _rebuildSnapshotCache() {
      const snapshot = this._buildSnapshot();
      this._hookPatch = null;
      if (typeof this.postScanHook === "function") {
        const patch = this.postScanHook(snapshot, this);
        if (patch && typeof patch === "object") {
          this._hookPatch = cloneValue(patch);
          for (const key of Object.keys(this._hookPatch)) snapshot[key] = this._hookPatch[key];
        }
      }
      this._cachedSnapshot = snapshot;
      return this;
    }

    getSnapshot() {
      if (!this._cachedSnapshot) this._rebuildSnapshotCache();
      return cloneValue(this._cachedSnapshot);
    }
  }

  function evaluateMathFormula(formula, vars) {
    const src = String(formula || "").replace(/\s+/g, "");
    if (!src) return 0;
    const tokens = [];
    let i = 0;
    while (i < src.length) {
      const rest = src.slice(i);
      let m = /^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/.exec(rest);
      if (m) { tokens.push({ type: "num", value: Number(m[0]) }); i += m[0].length; continue; }
      m = /^(?:v[1-4]|x|y)/i.exec(rest);
      if (m) { tokens.push({ type: "var", value: m[0].toLowerCase() }); i += m[0].length; continue; }
      m = /^[()+\-*/]/.exec(rest);
      if (m) { tokens.push({ type: "op", value: m[0] }); i += m[0].length; continue; }
      throw new Error("Unsupported math formula");
    }
    let pos = 0;
    function peek() { return tokens[pos] || null; }
    function parseExpr() {
      let left = parseTerm();
      while (peek() && peek().type === "op" && (peek().value === "+" || peek().value === "-")) {
        const op = tokens[pos++].value;
        const right = parseTerm();
        left = op === "+" ? left + right : left - right;
      }
      return left;
    }
    function parseTerm() {
      let left = parseUnary();
      while (peek() && peek().type === "op" && (peek().value === "*" || peek().value === "/")) {
        const op = tokens[pos++].value;
        const right = parseUnary();
        if (op === "*") left = left * right;
        else {
          if (right === 0) {
            const err = new Error("Division by zero");
            err.code = "DIV_ZERO";
            throw err;
          }
          left = left / right;
        }
      }
      return left;
    }
    function parseUnary() {
      if (peek() && peek().type === "op" && (peek().value === "+" || peek().value === "-")) {
        const op = tokens[pos++].value;
        const value = parseUnary();
        return op === "-" ? -value : value;
      }
      return parsePrimary();
    }
    function parsePrimary() {
      const tok = peek();
      if (!tok) throw new Error("Unexpected end of formula");
      if (tok.type === "num") { pos++; return tok.value; }
      if (tok.type === "var") {
        pos++;
        const key = tok.value.toLowerCase();
        return key === "x" ? asNumber(vars.v1, 0) : key === "y" ? asNumber(vars.v2, 0) : asNumber(vars[key], 0);
      }
      if (tok.type === "op" && tok.value === "(") {
        pos++;
        const value = parseExpr();
        if (!peek() || peek().type !== "op" || peek().value !== ")") throw new Error("Missing closing parenthesis");
        pos++;
        return value;
      }
      throw new Error("Unexpected token in formula");
    }
    const result = parseExpr();
    if (pos !== tokens.length) throw new Error("Unexpected trailing tokens");
    if (!Number.isFinite(result)) {
      const err = new Error("Non-finite math result");
      err.code = "DIV_ZERO";
      throw err;
    }
    return result;
  }

  function loadIR(ir) {
    const engine = new PlcSimEngine();
    engine.loadIR(ir);
    return engine;
  }

  return {
    PlcSimEngine,
    loadIR,
    parseDurationMs,
    evaluateMathFormula,
    SUPPORTED_OPCODES,
    normKey,
    normalizeAddress,
    normalizeOpcode,
    parseAddress,
    asBool,
    asNumber,
    cloneValue,
    getParam,
    getNumberParam,
    getTimeParam
  };
});
