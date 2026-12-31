(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("../sim_core.js"),);
  } else {
    root.PlcSimLogoNormalize = factory(root.PlcSimCore,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (core) {
  "use strict";
  const normKey = core.normKey;
  const parseAddress = core.parseAddress;
  const getParam = core.getParam;
  const coreSupportedOpcodes = core.SUPPORTED_OPCODES || new Set();
  const LOGO_DIGITAL_RANGES = { I: 24, Q: 20, M: 64, C: 4, F: 4, IN: 16, OUT: 16 };
  const LOGO_ANALOG_RANGES = { AI: 8, AQ: 8, AM: 64 };
  const BACKLIGHT_IDS = ["M8", "M25", "M26", "M27", "M28", "M29", "M30", "M31"];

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
    "HOURS_COUNTER": "HOURS",
    "HOURSCOUNTER": "HOURS",
    "HOURS_COUNTER_BLOCK": "HOURS",
    "HOURSCOUNTERBLOCK": "HOURS",
    "THRESHOLD_TRIGGER": "FREQ",
    "THRESHOLDTRIGGER": "FREQ",
    "THRESHOLD_TRIGGER_BLOCK": "FREQ",
    "THRESHOLDTRIGGERBLOCK": "FREQ",
    "TRIGGER_BLOCK": "FREQ",
    "TRIGGERBLOCK": "FREQ",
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
    "STAIR": "OFF_DELAY_PREWARN",
    "STAIRSWITCH": "OFF_DELAY_PREWARN",
    "STAIRS_SWITCH": "OFF_DELAY_PREWARN",
    "STAIRWAY": "OFF_DELAY_PREWARN",
    "STAIRWAY_SWITCH": "OFF_DELAY_PREWARN",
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
    "FALSE": "LO",
    "UDF_IN": "I",
    "UDF_OUT": "Q",
    "X": "SINK"
  };

  function normalizeOpcode(raw) {
    const key = normKey(raw).replace(/\s+/g, " ");
    if (!key) return "";
    const compact = key.replace(/[\s-]+/g, "_");
    if (OPCODE_ALIASES[key]) return OPCODE_ALIASES[key];
    if (OPCODE_ALIASES[compact]) return OPCODE_ALIASES[compact];
    if (OPCODE_ALIASES[compact.replace(/_/g, "")]) return OPCODE_ALIASES[compact.replace(/_/g, "")];
    if (key.includes("/")) return key;
    return compact;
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

  const LCD_ARROW_GLYPHS = {
    "\u0080": "\u2191",
    "\u0081": "\u2193",
    "\u0082": "\u2190",
    "\u0083": "\u2192"
  };

  function decodeLcdGlyphs(text) {
    return String(text).replace(/[\u0080-\u0083]/g, (ch) => LCD_ARROW_GLYPHS[ch] || ch);
  }

  // Private-use placeholders keep escaped \, { and } safe while RTF control
  // words and group braces are stripped, then restore them as literal text.
  const RTF_ESC_BS = "\uE000";
  const RTF_ESC_LBRACE = "\uE001";
  const RTF_ESC_RBRACE = "\uE002";

  function rtfToLines(raw) {
    if (typeof raw !== "string" || !raw) return [];
    let text = raw;
    if (text.replace(/^\s+/, "").startsWith("{\\rtf")) {
      text = text
        .replace(/\\\\/g, RTF_ESC_BS)
        .replace(/\\\{/g, RTF_ESC_LBRACE)
        .replace(/\\\}/g, RTF_ESC_RBRACE)
        .replace(/\{\\\*(?:[^{}]|\{[^{}]*\})*\}/g, "")
        .replace(/\{\\(?:fonttbl|colortbl|stylesheet|info)(?:[^{}]|\{[^{}]*\})*\}/g, "")
        .replace(/\\par\b ?|\\line\b ?/g, "\n")
        .replace(/\\tab\b ?/g, "\t")
        .replace(/\\'([0-9a-fA-F]{2})/g, (_m, hex) => {
          try { return String.fromCharCode(parseInt(hex, 16)); } catch (_e) { return ""; }
        })
        .replace(/\\[a-zA-Z]+-?\d* ?/g, "")
        .replace(/[{}]/g, "")
        .replace(new RegExp(RTF_ESC_BS, "g"), "\\")
        .replace(new RegExp(RTF_ESC_LBRACE, "g"), "{")
        .replace(new RegExp(RTF_ESC_RBRACE, "g"), "}");
    }
    // Keep blank lines and leading alignment spaces; only trailing whitespace
    // per line and a trailing empty line artifact are removed.
    const lines = text.replace(/\r/g, "").split("\n").map((s) => s.replace(/\s+$/, ""));
    while (lines.length > 0 && lines[lines.length - 1] === "") lines.pop();
    return lines.map((line) => decodeLcdGlyphs(line));
  }

  function isValidLogoAddress(parsed) {
    if (!parsed) return false;
    if (Object.prototype.hasOwnProperty.call(LOGO_DIGITAL_RANGES, parsed.prefix)) {
      return parsed.number >= 1 && parsed.number <= LOGO_DIGITAL_RANGES[parsed.prefix];
    }
    if (Object.prototype.hasOwnProperty.call(LOGO_ANALOG_RANGES, parsed.prefix)) {
      return parsed.number >= 1 && parsed.number <= LOGO_ANALOG_RANGES[parsed.prefix];
    }
    return false;
  }

  function mergeMetaParams(params, meta, blockId) {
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

  function keyAddress(rawBlock, params, opcode) {
    const paramAddr = getParam({ params }, ["address", "addr", "operand", "io_address", "ioAddress"], "");
    const candidates = [paramAddr, rawBlock.name, rawBlock.id, opcode, rawBlock.opcode];
    for (const candidate of candidates) {
      const parsed = parseAddress(candidate);
      if (isValidLogoAddress(parsed)) return parsed;
    }
    return null;
  }

  function kindForOpcode(opcode) {
    if (opcode === "POWER_RAIL" || opcode === "HI" || opcode === "LO") return "power";
    if (opcode === "CONTACT" || opcode === "NC_CONTACT" || opcode === "COIL" ||
        opcode === "ANALOG_CONTACT" || opcode === "ANALOG_COIL") return "ladder";
    if (opcode === "I" || opcode === "Q" || opcode === "M" || opcode === "AI" || opcode === "AQ" || opcode === "AM") return "io";
    if (opcode === "MSG") return "message";
    if (opcode === "TON" || opcode === "TOF" || opcode === "TON/TOF" || opcode === "TONR" ||
        opcode === "TP" || opcode === "WIPE" || opcode === "APULSE" || opcode === "SPULSE" ||
        opcode === "PULSEGEN" || opcode === "OFF_DELAY_PREWARN") return "timer";
    if (opcode === "CTU" || opcode === "CTD" || opcode === "CTUD" || opcode === "HOURS" || opcode === "FREQ") return "counter";
    if (opcode === "MOVE") return "move";
    if (opcode === "SINK") return "sink";
    if (opcode === "AMPLIFIER" || opcode === "ACMP" || opcode === "ATHR" || opcode === "AMUX" || opcode === "AMATH") return "analog";
    if (opcode === "AND" || opcode === "NAND" || opcode === "OR" || opcode === "NOR" || opcode === "XOR" ||
        opcode === "NOT" || opcode === "AND_EDGE" || opcode === "NAND_EDGE" || opcode === "RS" || opcode === "SR" ||
        opcode === "PULSE" || opcode === "R_TRIG" || opcode === "F_TRIG") return "logic";
    return "unsupported";
  }

  function isSupportedLogoOpcode(opcode) {
    if (coreSupportedOpcodes.has(opcode)) return true;
    const parsed = parseAddress(opcode);
    return Boolean(parsed && (parsed.prefix === "I" || parsed.prefix === "Q" || parsed.prefix === "M" ||
      parsed.prefix === "IN" || parsed.prefix === "OUT" ||
      parsed.prefix === "AI" || parsed.prefix === "AQ" || parsed.prefix === "AM") &&
      parsed.number >= 1 && parsed.number <= (LOGO_DIGITAL_RANGES[parsed.prefix] || LOGO_ANALOG_RANGES[parsed.prefix] || 0));
  }

  function nodeAddress(node) {
    const op = node.op;
    const paramAddr = getParam({ params: node.params || {} }, ["address", "addr", "operand", "io_address", "ioAddress"], "");
    const nameFirst = op === "CONTACT" || op === "NC_CONTACT" || op === "ANALOG_CONTACT" || op === "COIL" || op === "ANALOG_COIL";
    const ioOps = op === "I" || op === "Q" || op === "M" || op === "AI" || op === "AQ" || op === "AM";
    const candidates = nameFirst
      ? [paramAddr, node.name, node.id, node.op]
      : ioOps
        ? [paramAddr, node.id, node.name, node.op]
        : [paramAddr, node.id, node.op];
    for (const candidate of candidates) {
      const parsed = parseAddress(candidate);
      if (isValidLogoAddress(parsed)) return parsed;
    }
    return null;
  }

  return { LOGO_DIGITAL_RANGES, LOGO_ANALOG_RANGES, BACKLIGHT_IDS, OPCODE_ALIASES,
    normalizeOpcode, formatValue, decodeLcdGlyphs, rtfToLines, isValidLogoAddress,
    mergeMetaParams, keyAddress, kindForOpcode, isSupportedLogoOpcode, nodeAddress };
});
