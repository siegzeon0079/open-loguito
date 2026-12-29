/* open-loguito standalone pure-JS simulation core (zero dependencies).
 * Works as a classic browser <script>, an ES module import (Node), and CommonJS.
 * Deterministic scan-cycle engine: no timers, no Date.now(), no network access.
 */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module && module.exports) {
    module.exports = api;
    module.exports.PlcSimEngine = api.PlcSimEngine;
    module.exports.loadLogoProgram = api.loadLogoProgram;
    module.exports.parseDurationMs = api.parseDurationMs;
    module.exports.OPCODE_ALIASES = api.OPCODE_ALIASES;
  } else {
    root.OpenLoguitoSim = api;
    root.PlcSimEngine = api.PlcSimEngine;
    root.loadLogoProgram = api.loadLogoProgram;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const DIGITAL_RANGES = { I: 24, Q: 20, M: 64, C: 4, F: 4 };
  const ANALOG_RANGES = { AI: 8, AQ: 8, AM: 64 };
  const BACKLIGHT_IDS = ["M8", "M25", "M26", "M27", "M28", "M29", "M30", "M31"];
  const ADDRESS_RE = /^(AI|AQ|AM|I|Q|M|C|F)(\d+)$/i;

  const OPCODE_ALIASES = {
    "AND&": "AND",
    "NAND&": "NAND",
    "AND WITH EDGE EVALUATION": "AND_EDGE",
    "NAND WITH EDGE EVALUATION": "NAND_EDGE",
    "PULSE_RELAY": "PULSE",
    "PULSERELAY": "PULSE",
    "PulseRelay": "PULSE",
    "WipingRelay": "WIPE",
    "UpDownCounter": "CTUD",
    "AnalogComparator": "ACMP",
    "AnalogThresholdTrigger": "ATHR",
    "AnalogAmplifier": "AMPLIFIER",
    "AnalogMux": "AMUX",
    "MathInstruction": "AMATH",
    "PulseGenerator": "PULSEGEN",
    "LATCHING_RELAY": "RS",
    "LATCHINGRELAY": "RS",
    "WIPING_RELAY": "WIPE",
    "WIPINGRELAY": "WIPE",
    "RTRIG": "R_TRIG",
    "FTRIG": "F_TRIG",
    "TON_TOF": "TON/TOF",
    "TONTOF": "TON/TOF",
    "TONTOF_DELAY": "TON/TOF",
    "PULSEGENERATOR": "PULSEGEN",
    "PULSE_GENERATOR": "PULSEGEN",
    "ASYNC_PULSE": "APULSE",
    "ASYNCPULSEGENERATOR": "APULSE",
    "ASYNC_PULSE_GENERATOR": "APULSE",
    "SYMMETRICAL_PULSE_GENERATOR": "SPULSE",
    "SYMMETRICALPULSEGENERATOR": "SPULSE",
    "SYM_PULSE_GENERATOR": "SPULSE",
    "UP_DOWN_COUNTER": "CTUD",
    "UPDOWNCOUNTER": "CTUD",
    "UPDOWN": "CTUD",
    "ANALOG_COMPARATOR": "ACMP",
    "ANALOGCOMPARATOR": "ACMP",
    "ANALOG_THRESHOLD_TRIGGER": "ATHR",
    "ANALOGTHRESHOLDTRIGGER": "ATHR",
    "ANALOG_AMPLIFIER": "AMPLIFIER",
    "ANALOGAMPLIFIER": "AMPLIFIER",
    "ANALOG_MUX": "AMUX",
    "ANALOGMUX": "AMUX",
    "MATH_INSTRUCTION": "AMATH",
    "MATHINSTRUCTION": "AMATH",
    "MATH": "AMATH",
    "ARITHMETIC": "AMATH",
    "ARITHMETIK": "AMATH",
    "ANALOG_MATH": "AMATH",
    "ANALOGMATH": "AMATH",
    "ANALOGMATHS": "AMATH",
    "MESSAGE_TEXT": "MSG",
    "MESSAGETEXT": "MSG",
    "TEXT": "MSG",
    "DIGITAL_INPUT": "I",
    "DIGITAL_OUTPUT": "Q",
    "ANALOG_INPUT": "AI",
    "ANALOG_OUTPUT": "AQ",
    "MARKER": "M",
    "ANALOG_MARKER": "AM",
    "SHIFT_REGISTER": "SHREG",
    "SHIFTREGISTER": "SHREG",
    "WEEKLY_TIMER": "WTIM",
    "YEARLY_TIMER": "YTIM",
    "ASTRONOMICAL_CLOCK": "ASTRO",
    "PI_CONTROLLER": "PI",
    "PID": "PI",
    "NETWORK_INPUT": "NI",
    "NETWORK_OUTPUT": "NQ",
    "NETWORK_ANALOG_INPUT": "NAI",
    "NETWORK_ANALOG_OUTPUT": "NAQ",
    "TRUE": "HI",
    "FALSE": "LO"
  };

  const SUPPORTED_OPCODES = new Set([
    "AND", "AND_EDGE", "NAND", "NAND_EDGE", "OR", "NOR", "XOR", "NOT",
    "RS", "SR", "PULSE", "WIPE", "R_TRIG", "F_TRIG",
    "TON", "TOF", "TON/TOF", "TONR", "TP", "APULSE", "SPULSE", "PULSEGEN",
    "CTU", "CTD", "CTUD",
    "AMPLIFIER", "ACMP", "ATHR", "AMUX", "AMATH",
    "MSG",
    "I", "Q", "M", "C", "F", "AI", "AQ", "AM",
    "HI", "LO", "CONTACT", "NC_CONTACT", "COIL", "ANALOG_CONTACT", "ANALOG_COIL",
    "KEY", "TD_KEY", "CKEY", "UDF_IN", "UDF_OUT", "X", "POWER_RAIL"
  ]);

  const PIN_ALIASES = {
    TON: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    TOF: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    TP: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    TONR: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    "TON/TOF": { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    WIPE: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", T: "PT", TIME: "PT", RESET: "R" },
    APULSE: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", RESET: "R" },
    SPULSE: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", RESET: "R" },
    PULSEGEN: { TRG: "IN", TRIG: "IN", TRIGGER: "IN", EN: "IN", RESET: "R" },
    CTUD: { CNT: "CU", CU: "CU", UP: "CU", DIR: "CD", CD: "CD", DOWN: "CD", RESET: "R", LOAD: "LD", ON: "PV", OFF: "OFF" },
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
    MSG: { ENABLE: "EN", TRG: "EN", IN: "EN" }
  };

  const PIN_DEFAULTS = {
    TON: ["IN", "PT", "R"],
    TOF: ["IN", "PT", "R"],
    TP: ["IN", "PT", "R"],
    TONR: ["IN", "PT", "R"],
    "TON/TOF": ["IN", "PT", "R"],
    WIPE: ["IN", "PT", "R"],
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
    MSG: ["EN"]
  };

  function normKey(value) {
    return String(value == null ? "" : value).trim().toUpperCase();
  }

  function normalizeOpcode(raw) {
    let key = normKey(raw).replace(/\s+/g, " ");
    if (!key) return "";
    const compact = key.replace(/[\s-]+/g, "_");
    if (OPCODE_ALIASES[key]) return OPCODE_ALIASES[key];
    if (OPCODE_ALIASES[compact]) return OPCODE_ALIASES[compact];
    if (OPCODE_ALIASES[compact.replace(/_/g, "")]) return OPCODE_ALIASES[compact.replace(/_/g, "")];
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

  function formatValue(value) {
    if (typeof value === "number") {
      if (!Number.isFinite(value)) return "0";
      if (Object.is(value, -0)) return "0";
      if (Number.isInteger(value)) return String(value);
      return String(Math.round(value * 10000) / 10000);
    }
    if (typeof value === "boolean") return value ? "1" : "0";
    if (value === null || value === undefined) return "0";
    return String(value);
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

  function parseAddress(addr) {
    const text = normalizeAddress(addr);
    const m = ADDRESS_RE.exec(text);
    if (!m) return null;
    return { text, prefix: m[1], number: Number(m[2]) };
  }

  function isValidIoAddress(parsed) {
    if (!parsed) return false;
    if (parsed.prefix in DIGITAL_RANGES) {
      return parsed.number >= 1 && parsed.number <= DIGITAL_RANGES[parsed.prefix];
    }
    if (parsed.prefix in ANALOG_RANGES) {
      return parsed.number >= 1 && parsed.number <= ANALOG_RANGES[parsed.prefix];
    }
    return false;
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

  function rtfToLines(raw) {
    if (typeof raw !== "string" || !raw) return [];
    let text = raw;
    if (text.replace(/^\s+/, "").startsWith("{\\rtf")) {
      text = text
        .replace(/\{\\\*(?:[^{}]|\{[^{}]*\})*\}/g, "")
        .replace(/\{\\(?:fonttbl|colortbl|stylesheet|info)(?:[^{}]|\{[^{}]*\})*\}/g, "")
        .replace(/\\par\b|\\line\b/g, "\n")
        .replace(/\\tab\b/g, "\t")
        .replace(/\\'([0-9a-fA-F]{2})/g, (_m, hex) => {
          try { return String.fromCharCode(parseInt(hex, 16)); } catch (_e) { return ""; }
        })
        .replace(/\\[a-zA-Z]+-?\d* ?/g, "")
        .replace(/\\[{}\\]/g, (m) => m.slice(1))
        .replace(/[{}]/g, "");
    }
    return text.replace(/\r/g, "").split("\n").map((s) => s.trim()).filter((s) => s !== "");
  }

  class PlcSimEngine {
    constructor(program) {
      this.program = { name: "", blocks: [], connections: [] };
      this.blocks = [];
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
      this._writtenDigitalInScan = new Set();
      this._initRuntime();
      if (program !== undefined && program !== null) this.loadProgram(program);
    }

    _initAddressMaps() {
      const digital = {};
      const analog = {};
      for (const prefix of Object.keys(DIGITAL_RANGES)) {
        for (let i = 1; i <= DIGITAL_RANGES[prefix]; i++) digital[prefix + i] = false;
      }
      for (const prefix of Object.keys(ANALOG_RANGES)) {
        for (let i = 1; i <= ANALOG_RANGES[prefix]; i++) analog[prefix + i] = 0;
      }
      this.digital = digital;
      this.analog = analog;
    }

    _initRuntime() {
      this._initAddressMaps();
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
      if (op === "TON" || op === "TOF" || op === "TON/TOF" || op === "TONR" || op === "TP" || op === "WIPE" ||
          op === "APULSE" || op === "SPULSE" || op === "PULSEGEN") {
        return { etMs: 0, q: false, prevIn: false, phase: "idle", active: false };
      }
      if (op === "CTU" || op === "CTD" || op === "CTUD") {
        const start = Math.round(getNumberParam(block, ["start", "start_value", "startValue", "initial"], 0));
        return { count: start, q: false, prevCnt: false, prevInput: false };
      }
      if (op === "RS" || op === "SR" || op === "PULSE") return { q: false, prevIn: false };
      if (op === "AND_EDGE" || op === "NAND_EDGE" || op === "R_TRIG" || op === "F_TRIG") {
        return { q: false, prevIn: false };
      }
      if (op === "ATHR") return { q: false, prevIn: false, etMs: 0 };
      return { q: false };
    }

    _initialBlockOutput(block) {
      if (block.unsupported) return false;
      const op = block.opcode;
      if (op === "POWER_RAIL" || op === "HI") return true;
      if (op === "LO") return false;
      if (op === "AMPLIFIER" || op === "AMUX" || op === "AMATH" || op === "AM" || op === "AQ" || op === "AI" || op === "ANALOG_CONTACT" || op === "ANALOG_COIL") return 0;
      if (op === "I" || op === "Q" || op === "M" || op === "C" || op === "F") {
        const addr = this._addressOfBlock(block);
        if (addr && addr.prefix in ANALOG_RANGES) return asNumber(this.analog[addr.text], 0);
        return false;
      }
      if (parseAddress(op) && parseAddress(op).prefix in ANALOG_RANGES) return 0;
      return false;
    }

    _addressOfBlock(block) {
      const paramAddr = getParam(block, ["address", "addr", "operand", "io_address", "ioAddress"], "");
      const op = block.opcode;
      const nameFirstOps = op === "CONTACT" || op === "NC_CONTACT" || op === "ANALOG_CONTACT" ||
        op === "COIL" || op === "ANALOG_COIL" || op === "KEY" || op === "TD_KEY" || op === "CKEY";
      const ioOps = op === "I" || op === "Q" || op === "M" || op === "C" || op === "F" ||
        op === "AI" || op === "AQ" || op === "AM";
      const candidates = nameFirstOps
        ? [paramAddr, block.name, block.id, block.opcode]
        : ioOps
          ? [paramAddr, block.id, block.name, block.opcode]
          : [paramAddr, block.id, block.opcode];
      for (const candidate of candidates) {
        const parsed = parseAddress(candidate);
        if (isValidIoAddress(parsed)) return parsed;
      }
      return null;
    }

    _isAddressInput(op) {
      if (op === "I" || op === "AI" || op === "C" || op === "F" ||
          op === "KEY" || op === "TD_KEY" || op === "CKEY" || op === "HI" || op === "LO" || op === "POWER_RAIL") return true;
      const parsed = parseAddress(op);
      return Boolean(parsed && (parsed.prefix === "I" || parsed.prefix === "AI" || parsed.prefix === "C" || parsed.prefix === "F"));
    }

    _isAddressOutput(op) {
      if (op === "Q" || op === "AQ" || op === "M" || op === "AM" ||
          op === "COIL" || op === "ANALOG_COIL" || op === "UDF_OUT" || op === "X") return true;
      const parsed = parseAddress(op);
      return Boolean(parsed && (parsed.prefix === "Q" || parsed.prefix === "AQ" || parsed.prefix === "M" || parsed.prefix === "AM"));
    }

    loadLogoProgram(program) {
      return this.loadProgram(program);
    }

    loadProgram(program) {
      const normalized = this._normalizeProgram(program);
      this.program = normalized.program;
      this.blocks = normalized.blocks;
      this.blocksByKey = new Map(this.blocks.map((b) => [b.key, b]));
      this.incomingByKey = new Map();
      for (const block of this.blocks) this.incomingByKey.set(block.key, []);
      for (const edge of normalized.connections) {
        const target = this.blocksByKey.get(String(edge.target_block || "").toLowerCase());
        if (!target) continue;
        const key = target.key;
        if (!this.incomingByKey.has(key)) this.incomingByKey.set(key, []);
        this.incomingByKey.get(key).push(edge);
      }
      this.unsupportedBlocks = [];
      this.loadWarnings = [];
      for (const block of this.blocks) {
        block.unsupported = !this._isSupportedOpcode(block.opcode);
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
      return this;
    }

    _isSupportedOpcode(opcode) {
      if (SUPPORTED_OPCODES.has(opcode)) return true;
      const parsed = parseAddress(opcode);
      return Boolean(parsed && parsed.prefix in DIGITAL_RANGES || parsed && parsed.prefix in ANALOG_RANGES);
    }

    _normalizeProgram(program) {
      const result = { program: { name: "", blocks: [], connections: [] }, blocks: [], connections: [] };
      if (!program || typeof program !== "object") return result;
      const diagrams = Array.isArray(program.diagrams) ? program.diagrams : [program];
      const allBlocks = [];
      const allConnections = [];
      const usedIds = new Set();
      const meta = { timers: new Map(), counters: new Map(), pids: new Map(), messages: new Map() };
      const metaSources = [program].concat(diagrams || []);
      for (const source of metaSources) {
        if (!source || typeof source !== "object") continue;
        for (const item of Array.isArray(source.timers) ? source.timers : []) {
          const id = normKey(item && (item.block_id || item.blockId || item.id));
          if (id) meta.timers.set(id, item);
        }
        for (const item of Array.isArray(source.counters) ? source.counters : []) {
          const id = normKey(item && (item.block_id || item.blockId || item.id));
          if (id) meta.counters.set(id, item);
        }
        for (const item of Array.isArray(source.pids) ? source.pids : []) {
          const id = normKey(item && (item.block_id || item.blockId || item.id));
          if (id) meta.pids.set(id, item);
        }
        for (const item of Array.isArray(source.messages) ? source.messages : []) {
          const id = normKey(item && (item.block_id || item.blockId || item.id));
          if (id) meta.messages.set(id, item);
        }
      }
      result.program.name = String(program.name || program.path || "");
      result.program.kind = String(program.kind || program.format_id || "program");
      result.program.hardware = String(program.hardware || "");
      this.hardware = result.program.hardware;

      let diagramIndex = 0;
      for (const diagram of diagrams) {
        if (!diagram || typeof diagram !== "object") continue;
        const rawBlocks = Array.isArray(diagram.blocks) ? diagram.blocks : [];
        const idMap = new Map();
        const localBlocks = [];
        let blockIndex = 0;
        for (const raw of rawBlocks) {
          if (!raw || typeof raw !== "object") continue;
          const rawId = raw.id !== undefined && raw.id !== null && raw.id !== "" ? String(raw.id) : "B" + String(blockIndex + 1).padStart(3, "0");
          let id = rawId;
          if (usedIds.has(id.toLowerCase())) {
            let suffix = 2;
            while (usedIds.has((rawId + "_" + suffix).toLowerCase())) suffix++;
            id = rawId + "_" + suffix;
          }
          usedIds.add(id.toLowerCase());
          idMap.set(rawId.toLowerCase(), id);
          const params = raw.params && typeof raw.params === "object" ? cloneValue(raw.params) : {};
          const upperId = rawId.toUpperCase();
          this._mergeMetaParams(params, meta, upperId);
          const opcode = normalizeOpcode(raw.opcode !== undefined ? raw.opcode : raw.type);
          const block = {
            id,
            key: id.toLowerCase(),
            sourceId: rawId,
            opcode,
            name: raw.name !== undefined && raw.name !== null ? String(raw.name) : "",
            comment: raw.comment !== undefined && raw.comment !== null ? String(raw.comment) : "",
            params,
            unsupported: false,
            index: allBlocks.length
          };
          localBlocks.push(block);
          allBlocks.push(block);
          blockIndex++;
        }
        const rawConnections = Array.isArray(diagram.connections) ? diagram.connections : [];
        for (const conn of rawConnections) {
          if (!conn || typeof conn !== "object") continue;
          const isCut = Boolean(conn.is_cut || conn.isCut);
          const rawSrc = conn.source_block !== undefined && conn.source_block !== null ? conn.source_block
            : (conn.sourceBlock !== undefined && conn.sourceBlock !== null ? conn.sourceBlock
              : (conn.source !== undefined && conn.source !== null ? conn.source : ""));
          const rawDst = conn.target_block !== undefined && conn.target_block !== null ? conn.target_block
            : (conn.targetBlock !== undefined && conn.targetBlock !== null ? conn.targetBlock
              : (conn.target !== undefined && conn.target !== null ? conn.target : ""));
          const rawSrcPin = conn.source_pin !== undefined && conn.source_pin !== null ? conn.source_pin
            : (conn.sourcePin !== undefined && conn.sourcePin !== null ? conn.sourcePin : "");
          const rawDstPin = conn.target_pin !== undefined && conn.target_pin !== null ? conn.target_pin
            : (conn.targetPin !== undefined && conn.targetPin !== null ? conn.targetPin : "");
          const srcRaw = String(rawSrc).trim();
          const dstRaw = String(rawDst).trim();
          if (!srcRaw || !dstRaw) continue;
          const src = idMap.get(srcRaw.toLowerCase()) || srcRaw;
          const dst = idMap.get(dstRaw.toLowerCase()) || dstRaw;
          allConnections.push({
            source_block: src,
            source_pin: String(rawSrcPin),
            target_block: dst,
            target_pin: String(rawDstPin),
            negate: Boolean(conn.negate || conn.invert || conn.inverted),
            is_cut: isCut,
            kind: String(conn.kind || "wire"),
            index: allConnections.length
          });
        }
        diagramIndex++;
      }
      result.blocks = allBlocks;
      result.connections = allConnections;
      result.program.blocks = allBlocks;
      result.program.connections = allConnections;
      result.program.source = program;
      return result;
    }

    _mergeMetaParams(params, meta, blockId) {
      const setIfMissing = (key, value) => {
        if (value === undefined || value === null) return;
        if (!Object.prototype.hasOwnProperty.call(params, key) || params[key] === undefined || params[key] === null) {
          params[key] = value;
        }
      };
      const timer = meta.timers.get(blockId);
      if (timer) {
        setIfMissing("time", timer.param_time !== undefined ? timer.param_time : timer.time);
        setIfMissing("timerState", timer.passed_time);
      }
      const counter = meta.counters.get(blockId);
      if (counter) {
        setIfMissing("on", counter.on_threshold !== undefined && counter.on_threshold !== null ? counter.on_threshold : counter.count);
        setIfMissing("off", counter.off_threshold);
        setIfMissing("start", counter.start_value);
        setIfMissing("min", counter.min_value);
        setIfMissing("max", counter.max_value);
        setIfMissing("mode", counter.mode);
      }
      const pid = meta.pids.get(blockId);
      if (pid) {
        setIfMissing("sp", pid.setpoint);
        setIfMissing("kc", pid.loop_gain);
        setIfMissing("ti", pid.integral_timer);
        setIfMissing("direction", pid.direction);
      }
      const message = meta.messages.get(blockId);
      if (message) {
        for (const key of ["text_id", "textId", "char_set", "show_dest", "showDest", "show_on_web_server", "ticker_type", "priority", "prio", "ack", "message_line_rtf", "lines", "plain_text"]) {
          if (message[key] !== undefined && message[key] !== null) setIfMissing(key, message[key]);
        }
        if (!Object.prototype.hasOwnProperty.call(params, "lines") && typeof message.plain_text === "string") {
          params.lines = rtfToLines(message.plain_text);
        }
      }
    }

    _buildScanOrder() {
      const n = this.blocks.length;
      const indexByKey = new Map(this.blocks.map((b, i) => [b.key, i]));
      const indeg = new Array(n).fill(0);
      const outgoing = Array.from({ length: n }, () => []);
      for (const edge of this.program.connections || []) {
        const s = indexByKey.get(String(edge.source_block || "").toLowerCase());
        const t = indexByKey.get(String(edge.target_block || "").toLowerCase());
        if (s === undefined || t === undefined) continue;
        outgoing[s].push(t);
        indeg[t]++;
      }
      const remaining = new Set();
      for (let i = 0; i < n; i++) remaining.add(i);
      const order = [];
      while (remaining.size > 0) {
        let chosen = -1;
        for (let i = 0; i < n; i++) {
          if (remaining.has(i) && indeg[i] <= 0) { chosen = i; break; }
        }
        if (chosen < 0) {
          for (let i = 0; i < n; i++) {
            if (remaining.has(i)) { chosen = i; break; }
          }
        }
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
        const parsed = parseAddress(addr);
        if (!isValidIoAddress(parsed)) return;
        if (parsed.prefix === "I" || parsed.prefix === "C" || parsed.prefix === "F") {
          digitalInputs.add(parsed.text);
          inputs.add(parsed.text);
        } else if (parsed.prefix === "Q") {
          digitalOutputs.add(parsed.text);
          outputs.add(parsed.text);
        } else if (parsed.prefix === "AI") {
          analogInputs.add(parsed.text);
          analogs.add(parsed.text);
        } else if (parsed.prefix === "AQ") {
          analogOutputs.add(parsed.text);
          analogs.add(parsed.text);
        } else if (parsed.prefix === "AM") {
          analogs.add(parsed.text);
        }
      };
      for (const block of this.blocks) {
        const op = block.opcode;
        const addr = this._addressOfBlock(block);
        if (addr) {
          if (op === "I" || op === "AI" || op === "Q" || op === "AQ" || op === "M" || op === "AM" || op === "C" || op === "F" ||
              op === "CONTACT" || op === "NC_CONTACT" || op === "ANALOG_CONTACT" || op === "COIL" || op === "ANALOG_COIL" ||
              op === "KEY" || op === "TD_KEY" || op === "CKEY" ||
              parseAddress(op) || block.id.toUpperCase().match(ADDRESS_RE)) {
            add(addr.text);
          }
          const incoming = this.incomingByKey.get(block.key) || [];
          if (addr.prefix === "M" && incoming.length === 0 && (op === "M" || parseAddress(op))) {
            unwiredMarkers.add(addr.text);
          }
        }
        const opAddr = parseAddress(op);
        if (isValidIoAddress(opAddr) && (opAddr.prefix === "Q" || opAddr.prefix === "AQ")) {
          add(opAddr.text);
        }
        const incoming = this.incomingByKey.get(block.key) || [];
        if (incoming.length === 0 && !block.unsupported && !addr &&
            op !== "POWER_RAIL" && op !== "HI" && op !== "LO" && op !== "MSG") {
          entryBlocks.push(block.id);
        }
      }
      for (const edge of this.program.connections || []) {
        add(edge.source_block);
        add(edge.target_block);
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
      return this;
    }

    setInput(addr, value) {
      const parsed = parseAddress(addr);
      if (!parsed) throw new TypeError("Unknown input address: " + addr);
      if (parsed.prefix in DIGITAL_RANGES) {
        const max = DIGITAL_RANGES[parsed.prefix];
        if (parsed.number < 1 || parsed.number > max) throw new RangeError("Digital address out of range: " + parsed.text);
        this.digital[parsed.text] = asBool(value);
      } else {
        const max = ANALOG_RANGES[parsed.prefix];
        if (parsed.number < 1 || parsed.number > max) throw new RangeError("Analog address out of range: " + parsed.text);
        const num = asNumber(value, 0);
        this.analog[parsed.text] = Number.isFinite(num) ? num : 0;
      }
      const block = this.blocks.find((b) => {
        const a = this._addressOfBlock(b);
        return a && a.text === parsed.text && (this._isAddressInput(b.opcode) || b.id.toUpperCase() === parsed.text);
      });
      if (block) this.blockOutputs[block.id] = parsed.prefix in DIGITAL_RANGES ? this.digital[parsed.text] : this.analog[parsed.text];
      return this;
    }

    setManualOverride(blockId, value) {
      const block = this._findBlock(blockId);
      const key = block ? block.id : String(blockId);
      this.manualOverrides[key] = value;
      this.blockOutputs[key] = value;
      return this;
    }

    clearManualOverride(blockId) {
      const block = this._findBlock(blockId);
      const key = block ? block.id : String(blockId);
      delete this.manualOverrides[key];
      return this;
    }

    _findBlock(blockId) {
      if (blockId === null || blockId === undefined) return null;
      return this.blocksByKey.get(String(blockId).trim().toLowerCase()) || null;
    }

    _resolveSource(sourceId, sourcePin) {
      const block = this._findBlock(sourceId);
      if (block) {
        const out = this.blockOutputs[block.id];
        if (out !== undefined) return out;
        const state = this.blockStates[block.id];
        if (state && state.q !== undefined) return state.q;
        return this._isAnalogOpcode(block.opcode) ? 0 : false;
      }
      const parsed = parseAddress(sourceId);
      if (parsed) {
        if (Object.prototype.hasOwnProperty.call(this.digital, parsed.text)) return this.digital[parsed.text];
        if (Object.prototype.hasOwnProperty.call(this.analog, parsed.text)) return this.analog[parsed.text];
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
      const lmaCounterPins = ["R", "CU", "CD"];
      resolved.forEach((item, idx) => {
        const rawPin = normKey(item.edge.target_pin);
        let pin;
        if (/^\d+$/.test(rawPin)) {
          const pi = Number(rawPin);
          if ((op === "CTUD" || op === "CTU") && pi < lmaCounterPins.length) {
            pin = lmaCounterPins[pi];
          } else {
            pin = defaults[pi] || ("IN" + (pi + 1));
          }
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
          const an = /^\d+$/.test(a.pin) ? Number(a.pin) : 9999;
          const bn = /^\d+$/.test(b.pin) ? Number(b.pin) : 9999;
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
        const parsed = parseAddress(s);
        if (parsed) {
          if (Object.prototype.hasOwnProperty.call(this.analog, parsed.text)) return asNumber(this.analog[parsed.text], fb);
          if (Object.prototype.hasOwnProperty.call(this.digital, parsed.text)) return this.digital[parsed.text] ? 1 : 0;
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
      this._writtenDigitalInScan = new Set();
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
      if (op === "MSG") return this._evalMessage(block);
      if (op === "HI" || op === "POWER_RAIL") return true;
      if (op === "LO") return false;
      if (op === "UDF_IN" || op === "UDF_OUT" || op === "X" || op === "CONTACT" || op === "NC_CONTACT" ||
          op === "COIL" || op === "ANALOG_COIL" || op === "ANALOG_CONTACT" || op === "KEY" || op === "TD_KEY" || op === "CKEY") {
        return this._evalGenericIO(block, op);
      }
      if (op === "I" || op === "Q" || op === "M" || op === "C" || op === "F" || op === "AI" || op === "AQ" || op === "AM" ||
          parseAddress(op)) {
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
          else { et += dtMs; q = et >= time; }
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
            et += dtMs;
            if (et >= time) q = true;
          }
          state.etMs = et; state.q = q;
        } else if (kind === "TP" || kind === "WIPE") {
          let active = Boolean(state.active);
          let startedNow = false;
          if (reset) {
            active = false;
            et = 0;
            q = false;
            state.prevIn = input;
          } else {
            const rising = input && !prevIn;
            if (!active && rising) {
              if (time > 0) {
                active = true;
                et = 0;
                q = true;
                startedNow = true;
              } else {
                q = false;
              }
            }
            if (active && !startedNow) {
              et += dtMs;
              if (et >= time) {
                active = false;
                et = 0;
                q = false;
              } else q = true;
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
            et += dtMs;
            if (et >= onTime) q = true;
          }
        } else {
          if (q) {
            if (phase !== "off") { phase = "off"; et = 0; }
            et += dtMs;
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
      if (reset) {
        active = false; q = false; et = 0; phase = "high";
      } else if (!input) {
        active = false; q = false; et = 0; phase = "high";
      } else {
        const rising = input && !prevIn;
        if (!active && rising) {
          active = true;
          phase = "high";
          et = 0;
          q = highTime > 0;
          if (highTime <= 0) q = false;
          startedNow = true;
        } else if (!active) {
          q = false;
        }
        if (active && !startedNow) {
          et += dtMs;
          let guard = 0;
          while (guard++ < 8) {
            if (phase === "high") {
              if (et >= highTime) {
                et -= highTime;
                if (lowTime > 0) { phase = "low"; q = false; }
                else { phase = "high"; q = highTime > 0; et = 0; break; }
                if (highTime <= 0) break;
              } else { q = true; break; }
            } else {
              if (et >= lowTime) {
                et -= lowTime;
                phase = "high";
                q = highTime > 0;
                if (lowTime <= 0) break;
              } else { q = false; break; }
            }
          }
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
      const cnt = asBool(this._pinValue(pins, ["CU", "CD", "CNT", "TRG", "IN"], false));
      const reset = asBool(this._pinValue(pins, ["R", "RESET"], false));
      const hasDirPin = this._hasPin(pins, ["CD", "DIR"]);
      let down = kind === "CTD";
      if (kind === "CTUD") {
        if (hasDirPin) down = asBool(this._pinValue(pins, ["CD", "DIR"], false));
        else {
          const dirParam = getParam(block, ["dir", "direction", "mode"], null);
          if (typeof dirParam === "string") down = /down|cd|dec/i.test(dirParam);
          else if (dirParam !== null) down = asBool(dirParam);
        }
      }
      const onValRaw = getParam(block, ["on", "on_threshold", "onThreshold", "PV", "preset", "threshold", "count"], 1);
      const on = Math.round(this._resolveNumericOrRef(onValRaw, 1));
      const offRaw = getParam(block, ["off", "off_threshold", "offThreshold"], null);
      const hasOff = offRaw !== null;
      const off = hasOff ? Math.round(this._resolveNumericOrRef(offRaw, on)) : on - 1;
      const start = Math.round(getNumberParam(block, ["start", "start_value", "startValue", "initial"], 0));
      const min = Math.round(getNumberParam(block, ["min", "min_value", "minValue"], Math.min(0, start)));
      const max = Math.round(getNumberParam(block, ["max", "max_value", "maxValue"], 9999));
      let count = Math.round(asNumber(state.count, start));
      let q = Boolean(state.q);
      const prevCnt = Boolean(state.prevCnt);
      if (reset) {
        count = start;
        q = false;
      } else if (cnt && !prevCnt) {
        if (down) count = Math.max(min, count - 1);
        else count = Math.min(max, count + 1);
      }
      state.prevCnt = cnt;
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
      state.dir = down ? "down" : "up";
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
      const candidates = [];
      for (let i = 0; i < 4; i++) {
        const fallbackRaw = getParam(block, ["v" + (i + 1)], null);
        const refBlock = typeof fallbackRaw === "string" ? this._findBlock(fallbackRaw.trim()) : null;
        if (refBlock) {
          candidates.push(this._resolveNumericOrRef(fallbackRaw, 0));
        } else if (i < analogInputs.length) {
          candidates.push(analogInputs[i]);
        } else if (fallbackRaw !== null) {
          candidates.push(this._resolveNumericOrRef(fallbackRaw, 0));
        } else if (analogInputs.length === 0 && i === 0) {
          candidates.push(0);
        }
      }
      if (candidates.length === 0) return 0;
      idx = idx % candidates.length;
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
      const vars = {
        v1: this._resolveNumericOrRef(getParam(block, ["v1"], 0), 0),
        v2: this._resolveNumericOrRef(getParam(block, ["v2"], 0), 0),
        v3: this._resolveNumericOrRef(getParam(block, ["v3"], 0), 0),
        v4: this._resolveNumericOrRef(getParam(block, ["v4"], 0), 0)
      };
      for (let i = 1; i <= 4; i++) {
        if (Object.prototype.hasOwnProperty.call(explicitVars, i)) vars["v" + i] = explicitVars[i];
      }
      let nextInputIndex = 1;
      for (let i = 0; i < analogInputs.length; i++) {
        while (nextInputIndex <= 4 && Object.prototype.hasOwnProperty.call(explicitVars, nextInputIndex)) nextInputIndex++;
        if (nextInputIndex <= 4) {
          vars["v" + nextInputIndex] = analogInputs[i];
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
        if (isValidIoAddress(parsed)) return "(" + String(this._resolveNumericOrRef(token, 0)) + ")";
        return match;
      });
      if (formula === "+" || formula === "-" || formula === "*" || formula === "/") {
        const a = analogInputs.length > 0 ? analogInputs[0] : vars.v1;
        const b = analogInputs.length > 1 ? analogInputs[1] : vars.v2;
        if (formula === "+") return a + b;
        if (formula === "-") return a - b;
        if (formula === "*") return a * b;
        if (b === 0) return 9999;
        return a / b;
      }
      if (/^[+-]?\d+(?:\.\d+)?$/.test(formula)) return Number(formula);
      try {
        const value = evaluateMathFormula(formula, vars);
        return Number.isFinite(value) ? value : 9999;
      } catch (err) {
        if (err && err.code === "DIV_ZERO") return 9999;
        return 0;
      }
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
      const prefix = addr ? addr.prefix : "";
      const isAnalog = prefix in ANALOG_RANGES;
      const addressText = addr ? addr.text : "";
      const opAddr = parseAddress(op);
      const isInput = op === "I" || op === "AI" || op === "C" || op === "F" ||
        (opAddr && (opAddr.prefix === "I" || opAddr.prefix === "AI" || opAddr.prefix === "C" || opAddr.prefix === "F"));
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
        const parsed = parseAddress(text);
        if (isValidIoAddress(parsed)) return { kind: "address", parsed };
        const refBlock = this._findBlock(text);
        if (refBlock && refBlock.key !== block.key) return { kind: "block", block: refBlock };
      }
      return null;
    }

    _evalGenericIO(block, op) {
      const resolved = this._resolveEdges(block);
      if (op === "KEY" || op === "TD_KEY" || op === "CKEY") {
        const addr = this._addressOfBlock(block);
        if (addr && Object.prototype.hasOwnProperty.call(this.digital, addr.text)) {
          return asBool(this.digital[addr.text]);
        }
        return resolved.length > 0 ? asBool(resolved[0].value) : false;
      }
      if (op === "ANALOG_CONTACT") {
        const operand = this._resolveContactOperand(block);
        if (operand) {
          if (operand.kind === "address") {
            return operand.parsed.prefix in ANALOG_RANGES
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
            operandBool = operand.parsed.prefix in ANALOG_RANGES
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
          return addr.prefix in ANALOG_RANGES ? asNumber(this.analog[addr.text], 0) : asBool(this.digital[addr.text]);
        }
        return false;
      }
      return resolved[0].value;
    }

    _syncAddressBlock(block, output) {
      if (block.unsupported) return;
      const op = block.opcode;
      if (op === "CONTACT" || op === "NC_CONTACT" || op === "ANALOG_CONTACT" ||
          op === "KEY" || op === "TD_KEY" || op === "CKEY" ||
          op === "I" || op === "AI" || op === "C" || op === "F") {
        return;
      }
      const opAddr = parseAddress(op);
      if (opAddr && (opAddr.prefix === "I" || opAddr.prefix === "AI" || opAddr.prefix === "C" || opAddr.prefix === "F")) {
        return;
      }
      const addr = this._addressOfBlock(block);
      let targetAddr = null;
      if (isValidIoAddress(opAddr) && (opAddr.prefix === "Q" || opAddr.prefix === "AQ" || opAddr.prefix === "M" || opAddr.prefix === "AM")) {
        targetAddr = opAddr;
      } else if (addr && addr.prefix !== "I" && addr.prefix !== "AI" && addr.prefix !== "C" && addr.prefix !== "F") {
        targetAddr = addr;
      }
      if (!targetAddr) return;
      if (targetAddr.prefix in ANALOG_RANGES) {
        this.analog[targetAddr.text] = asNumber(output, 0);
      } else if (targetAddr.prefix in DIGITAL_RANGES) {
        const boolVal = asBool(output);
        if (this._writtenDigitalInScan && this._writtenDigitalInScan.has(targetAddr.text)) {
          this.digital[targetAddr.text] = Boolean(this.digital[targetAddr.text]) || boolVal;
        } else {
          this.digital[targetAddr.text] = boolVal;
          if (this._writtenDigitalInScan) this._writtenDigitalInScan.add(targetAddr.text);
        }
      }
    }

    _messageRawLines(block) {
      let lines = getParam(block, ["lines"], null);
      if (Array.isArray(lines)) {
        const cleaned = lines.map((line) => String(line === null || line === undefined ? "" : line)).filter((line) => line !== "");
        if (cleaned.length > 0) return cleaned;
      }
      const plain = getParam(block, ["plain_text", "plainText", "text"], "");
      if (typeof plain === "string" && plain.trim() !== "") return rtfToLines(plain);
      const rtf = getParam(block, ["message_line_rtf", "messageLineRtf"], "");
      if (typeof rtf === "string" && rtf.trim() !== "") return rtfToLines(rtf);
      return [];
    }

    _interpolateLine(line) {
      return String(line).replace(/\[([A-Za-z][A-Za-z0-9_]*)(?:\.([A-Za-z0-9_]+))?\]/g, (match, token, field) => {
        const block = this._findBlock(token);
        if (block) {
          if (field) {
            const fieldUpper = normKey(field);
            const state = this.blockStates[block.id] || {};
            if (fieldUpper === "CNT" || fieldUpper === "COUNT") {
              if (state.count !== undefined) return formatValue(state.count);
            }
            if (fieldUpper === "ET" || fieldUpper === "ETMS" || fieldUpper === "TH" || fieldUpper === "TA") {
              if (state.etMs !== undefined) return formatValue(state.etMs);
            }
          }
          return formatValue(this.blockOutputs[block.id]);
        }
        const parsed = parseAddress(token);
        if (parsed) {
          if (Object.prototype.hasOwnProperty.call(this.digital, parsed.text)) return formatValue(this.digital[parsed.text]);
          if (Object.prototype.hasOwnProperty.call(this.analog, parsed.text)) return formatValue(this.analog[parsed.text]);
        }
        return match;
      });
    }

    _buildLcd() {
      const configured = [];
      this.blocks.forEach((block, index) => {
        if (block.opcode !== "MSG") return;
        const rawLines = this._messageRawLines(block);
        const lines = rawLines.map((line) => this._interpolateLine(line));
        const priority = getNumberParam(block, ["priority", "prio"], 0);
        const ackRaw = getParam(block, ["ack", "receipt"], false);
        const showDest = getParam(block, ["show_dest", "showDest", "destination", "dest"], "");
        const textId = getParam(block, ["text_id", "textId", "msg", "messageId"], null);
        configured.push({
          blockId: block.id,
          index,
          active: asBool(this.blockOutputs[block.id]),
          lines,
          text: lines.join("\n"),
          priority,
          ack: typeof ackRaw === "boolean" ? ackRaw : asBool(ackRaw),
          showDest: showDest === null || showDest === undefined ? "" : String(showDest),
          show_dest: showDest === null || showDest === undefined ? "" : String(showDest),
          textId
        });
      });
      const activeMessages = configured.filter((m) => m.active);
      activeMessages.sort((a, b) => (b.priority - a.priority) || (a.index - b.index));
      const chosen = activeMessages.length > 0 ? activeMessages[0] : null;
      const backlightFlags = {};
      for (const id of BACKLIGHT_IDS) {
        let value = asBool(this.digital[id]);
        if (!value) {
          const block = this._findBlock(id);
          if (block) value = asBool(this.blockOutputs[block.id]);
        }
        backlightFlags[id] = value;
      }
      let backlight = "default";
      if (backlightFlags.M29 || backlightFlags.M31) backlight = "red";
      else if (backlightFlags.M28 || backlightFlags.M30) backlight = "amber";
      else if (backlightFlags.M25 || backlightFlags.M26) {
        const v9 = /9\.[01]|0ba3/i.test(this.hardware || "");
        backlight = v9 ? "dark-green" : "white";
      } else if (backlightFlags.M27 || backlightFlags.M8) backlight = "amber";
      const result = {
        active: Boolean(chosen),
        blockId: chosen ? chosen.blockId : null,
        text: chosen ? chosen.text : "",
        activeText: chosen ? chosen.text : "",
        lines: chosen ? chosen.lines.slice() : [],
        priority: chosen ? chosen.priority : null,
        ack: chosen ? chosen.ack : null,
        showDest: chosen ? chosen.showDest : "",
        show_dest: chosen ? chosen.show_dest : "",
        textId: chosen ? chosen.textId : null,
        backlight,
        backlightColor: backlight,
        backlightFlags: cloneValue(backlightFlags),
        flags: cloneValue(backlightFlags),
        messages: configured.map((m) => cloneValue(m))
      };
      for (const id of BACKLIGHT_IDS) result[id] = backlightFlags[id];
      return result;
    }

    getSnapshot() {
      const lcd = this._buildLcd();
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
      const flags = cloneValue(lcd.backlightFlags);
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
        io: { digital: cloneValue(digital), analog: cloneValue(analog) },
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
        entryBlocks: this.entryBlocks.slice(),
        lcd,
        lcdText: lcd.text,
        backlightFlags: flags,
        backlight: cloneValue(flags),
        M25: flags.M25,
        M28: flags.M28,
        M29: flags.M29
      };
    }
  }

  function evaluateMathFormula(formula, vars) {
    const src = String(formula || "").replace(/\s+/g, "");
    if (!src) return 0;
    const tokens = [];
    let i = 0;
    while (i < src.length) {
      const rest = src.slice(i);
      let m = /^\d+(?:\.\d+)?/.exec(rest);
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

  function loadLogoProgram(parsedProject) {
    const engine = new PlcSimEngine();
    engine.loadProgram(parsedProject);
    return engine;
  }

  return {
    PlcSimEngine,
    loadLogoProgram,
    parseDurationMs,
    OPCODE_ALIASES,
    evaluateMathFormula
  };
});
