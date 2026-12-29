/* open-loguito LOGO!Soft Comfort adapter for the vendor-agnostic simulation core.
 * Translates parsed dossier JSON -> canonical SimProgramIR and supplies the
 * LOGO!-specific postScanHook (Message Text interpolation + LCD backlight).
 * Zero dependencies; classic browser <script> or CommonJS/Node import.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    var coreApi = require("./sim_core.js");
    var api = factory(coreApi);
    module.exports = api;
    module.exports.adaptLogoProgram = api.adaptLogoProgram;
    module.exports.loadLogoProgram = api.loadLogoProgram;
    module.exports.OPCODE_ALIASES = api.OPCODE_ALIASES;
    module.exports.normalizeOpcode = api.normalizeOpcode;
    module.exports.PlcSimEngine = coreApi.PlcSimEngine;
  } else {
    var coreApi = root.PlcSimCore || {};
    var api = factory(coreApi);
    root.OpenLoguitoSim = Object.assign({}, coreApi, api);
    root.loadLogoProgram = api.loadLogoProgram;
    root.SimAdapterLogo = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (core) {
  "use strict";

  const PlcSimEngine = core.PlcSimEngine;
  const normKey = core.normKey;
  const parseAddress = core.parseAddress;
  const asBool = core.asBool;
  const asNumber = core.asNumber;
  const cloneValue = core.cloneValue;
  const getParam = core.getParam;
  const getNumberParam = core.getNumberParam;
  const coreSupportedOpcodes = core.SUPPORTED_OPCODES || new Set();

  const LOGO_DIGITAL_RANGES = { I: 24, Q: 20, M: 64, C: 4, F: 4 };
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
    "X": "Q"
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
    if (opcode === "CTU" || opcode === "CTD" || opcode === "CTUD") return "counter";
    if (opcode === "MOVE") return "move";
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

  function discoverLogoIO(nodes, edges) {
    const inputs = new Set();
    const outputs = new Set();
    const analogs = new Set();
    const digitalInputs = new Set();
    const digitalOutputs = new Set();
    const analogInputs = new Set();
    const analogOutputs = new Set();
    const markers = new Set();
    const incomingCount = new Map();
    for (const edge of edges) incomingCount.set(edge.to, (incomingCount.get(edge.to) || 0) + 1);
    const add = (addr) => {
      const parsed = typeof addr === "string" ? parseAddress(addr) : addr;
      if (!isValidLogoAddress(parsed)) return;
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
    const nodeById = new Map(nodes.map((n) => [n.id.toLowerCase(), n]));
    for (const node of nodes) {
      const addr = nodeAddress(node);
      if (addr) {
        if (node.op === "I" || node.op === "AI" || node.op === "Q" || node.op === "AQ" || node.op === "M" || node.op === "AM" ||
            node.op === "CONTACT" || node.op === "NC_CONTACT" || node.op === "ANALOG_CONTACT" || node.op === "COIL" || node.op === "ANALOG_COIL" ||
            parseAddress(node.op) || /^[A-Za-z]+\d+$/.test(node.id)) {
          add(addr);
        }
        if (addr.prefix === "M" && !(incomingCount.get(node.id) || 0) && (node.op === "M" || parseAddress(node.op))) {
          markers.add(addr.text);
        }
      }
      const opAddr = parseAddress(node.op);
      if (isValidLogoAddress(opAddr) && (opAddr.prefix === "Q" || opAddr.prefix === "AQ")) add(opAddr);
    }
    for (const edge of edges) {
      add(edge.from);
      add(edge.to);
    }
    const sortAddr = (a, b) => {
      const pa = parseAddress(a);
      const pb = parseAddress(b);
      if (!pa || !pb) return a.localeCompare(b);
      if (pa.prefix !== pb.prefix) return pa.prefix.localeCompare(pb.prefix);
      return pa.number - pb.number;
    };
    const unsupported = nodes.filter((n) => {
      if (nodeById.get(n.id.toLowerCase()) && !isSupportedLogoOpcode(n.op)) return true;
      return false;
    }).map((n) => n.id);
    return {
      digitalInputs: Array.from(digitalInputs).sort(sortAddr),
      digitalOutputs: Array.from(digitalOutputs).sort(sortAddr),
      analogInputs: Array.from(analogInputs).sort(sortAddr),
      analogOutputs: Array.from(analogOutputs).sort(sortAddr),
      markers: Array.from(markers).sort(sortAddr),
      unsupported,
      ranges: {
        digital: { C: 4, F: 4 },
        digitalInputPrefixes: ["C", "F"]
      }
    };
  }

  function mapLmaPin(targetNode, rawPin) {
    const raw = normKey(rawPin);
    if (/^\d+$/.test(raw) && targetNode && targetNode.op === "CTUD") {
      const pins = ["R", "CU", "DIR"];
      const idx = Number(raw);
      if (idx < pins.length) return pins[idx];
    }
    if (/^\d+$/.test(raw) && targetNode && targetNode.op === "CTU") {
      const pins = ["R", "CU"];
      const idx = Number(raw);
      if (idx < pins.length) return pins[idx];
    }
    return String(rawPin);
  }

  function canonicalizeParamRefs(nodes) {
    const idByLower = new Map();
    for (const node of nodes) {
      idByLower.set(node.id.toLowerCase(), node.id);
      if (node.sourceId) idByLower.set(String(node.sourceId).toLowerCase(), node.id);
    }
    const walk = (value) => {
      if (Array.isArray(value)) return value.map(walk);
      if (value && typeof value === "object") {
        const out = {};
        for (const key of Object.keys(value)) out[key] = walk(value[key]);
        return out;
      }
      if (typeof value === "string") {
        const trimmed = value.trim();
        if (trimmed && idByLower.has(trimmed.toLowerCase())) return idByLower.get(trimmed.toLowerCase());
      }
      return value;
    };
    for (const node of nodes) node.params = walk(node.params || {});
  }

  function messageRawLines(block) {
    const lines = getParam(block, ["lines"], null);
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

  function findBlock(state, token) {
    if (state && typeof state._findBlock === "function") return state._findBlock(token);
    if (!state || !Array.isArray(state.blocks)) return null;
    const key = String(token || "").trim().toLowerCase();
    return state.blocks.find((b) => b.key === key || String(b.id).toLowerCase() === key) || null;
  }

  function interpolateLine(state, line) {
    return String(line).replace(/\[([A-Za-z][A-Za-z0-9_]*)(?:\.([A-Za-z0-9_]+))?\]/g, (match, token, field) => {
      const block = findBlock(state, token);
      if (block) {
        if (field) {
          const fieldUpper = normKey(field);
          const st = (state.blockStates && state.blockStates[block.id]) || {};
          if (fieldUpper === "CNT" || fieldUpper === "COUNT") {
            if (st.count !== undefined) return formatValue(st.count);
          }
          if (fieldUpper === "ET" || fieldUpper === "ETMS" || fieldUpper === "TH" || fieldUpper === "TA") {
            if (st.etMs !== undefined) return formatValue(st.etMs);
          }
        }
        return formatValue(state.blockOutputs ? state.blockOutputs[block.id] : undefined);
      }
      const parsed = parseAddress(token);
      if (parsed) {
        if (state.digital && Object.prototype.hasOwnProperty.call(state.digital, parsed.text)) {
          return formatValue(state.digital[parsed.text]);
        }
        if (state.analog && Object.prototype.hasOwnProperty.call(state.analog, parsed.text)) {
          return formatValue(state.analog[parsed.text]);
        }
      }
      return match;
    });
  }

  function buildLcd(state) {
    const configured = [];
    const blocks = Array.isArray(state.blocks) ? state.blocks : [];
    blocks.forEach((block, index) => {
      if (block.opcode !== "MSG") return;
      const rawLines = messageRawLines(block);
      const lines = rawLines.map((line) => interpolateLine(state, line));
      const priority = getNumberParam(block, ["priority", "prio"], 0);
      const ackRaw = getParam(block, ["ack", "receipt"], false);
      const showDest = getParam(block, ["show_dest", "showDest", "destination", "dest"], "");
      const textId = getParam(block, ["text_id", "textId", "msg", "messageId"], null);
      configured.push({
        blockId: block.id,
        index,
        active: asBool(state.blockOutputs ? state.blockOutputs[block.id] : false),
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
      let value = asBool(state.digital ? state.digital[id] : false);
      if (!value) {
        const block = findBlock(state, id);
        if (block) value = asBool(state.blockOutputs ? state.blockOutputs[block.id] : false);
      }
      backlightFlags[id] = value;
    }
    let backlight = "default";
    if (backlightFlags.M29 || backlightFlags.M31) backlight = "red";
    else if (backlightFlags.M28 || backlightFlags.M30) backlight = "amber";
    else if (backlightFlags.M25 || backlightFlags.M26) {
      const v9 = /9\.[01]|0ba3/i.test(state.hardware || "");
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

  function logoPostScanHook(snapshot, state) {
    const lcd = buildLcd(state);
    const flags = cloneValue(lcd.backlightFlags);
    return {
      lcd,
      lcdText: lcd.text,
      backlightFlags: flags,
      backlight: cloneValue(flags),
      M25: flags.M25,
      M28: flags.M28,
      M29: flags.M29
    };
  }

  function adaptLogoProgram(parsedProject) {
    const result = {
      nodes: [],
      edges: [],
      io: { digitalInputs: [], digitalOutputs: [], analogInputs: [], analogOutputs: [], markers: [], unsupported: [] },
      name: "",
      kind: "program",
      hardware: "",
      divZeroValue: 9999,
      postScanHook: logoPostScanHook
    };
    if (!parsedProject || typeof parsedProject !== "object") return result;
    const diagrams = Array.isArray(parsedProject.diagrams) ? parsedProject.diagrams : [parsedProject];
    result.name = String(parsedProject.name || parsedProject.path || "");
    result.kind = String(parsedProject.kind || parsedProject.format_id || "program");
    result.hardware = String(parsedProject.hardware || "");
    const meta = { timers: new Map(), counters: new Map(), pids: new Map(), messages: new Map() };
    const metaSources = [parsedProject].concat(diagrams || []);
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
    const usedIds = new Set();
    const rawEdges = [];
    for (const diagram of diagrams) {
      if (!diagram || typeof diagram !== "object") continue;
      const rawBlocks = Array.isArray(diagram.blocks) ? diagram.blocks : [];
      const idMap = new Map();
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
        mergeMetaParams(params, meta, rawId.toUpperCase());
        let opcode = normalizeOpcode(raw.opcode !== undefined ? raw.opcode : raw.type);
        if (opcode === "CTUD") {
          const mode = getParam({ params }, ["mode"], null);
          if (mode !== null && mode !== undefined && (params.dir === undefined || params.dir === null)) {
            params.dir = mode;
          }
        }
        if (opcode === "OFF_DELAY_PREWARN") {
          const setAlias = (canonical, names) => {
            const value = getParam({ params }, names, undefined);
            if (value !== undefined && value !== null && (params[canonical] === undefined || params[canonical] === null)) {
              params[canonical] = value;
            }
          };
          setAlias("time", ["time", "T", "delay", "duration", "pt"]);
          setAlias("warn_at", ["warn_at", "warnAt", "prewarn", "prewarn_at", "prewarning", "T!"]);
          setAlias("warn_time", ["warn_time", "warnTime", "prewarn_time", "prewarnTime", "prewarning_time", "blink_time", "T!L"]);
        }
        const name = raw.name !== undefined && raw.name !== null ? String(raw.name) : "";
        const rawOpcode = normKey(raw.opcode !== undefined ? raw.opcode : raw.type);
        if (opcode === "CKEY" || opcode === "TD_KEY" || opcode === "KEY" ||
            /^[CF]\d+$/.test(opcode) || /^[CF]\d+$/.test(rawOpcode)) {
          const parsed = keyAddress({ id: rawId, name }, params, opcode);
          if (parsed && !Object.prototype.hasOwnProperty.call(params, "address")) {
            params.address = parsed.text;
          }
          opcode = "I";
        }
        result.nodes.push({
          id,
          sourceId: rawId,
          kind: kindForOpcode(opcode),
          op: opcode,
          params,
          inputs: raw.inputs !== undefined ? cloneValue(raw.inputs) : [],
          initialState: raw.initialState && typeof raw.initialState === "object" ? cloneValue(raw.initialState) : null,
          name,
          comment: raw.comment !== undefined && raw.comment !== null ? String(raw.comment) : ""
        });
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
        rawEdges.push({
          from: src,
          sourcePin: String(rawSrcPin),
          to: dst,
          rawPin: String(rawDstPin),
          inverted: Boolean(conn.negate || conn.invert || conn.inverted),
          visualCut: isCut,
          kind: String(conn.kind || "wire")
        });
      }
    }
    canonicalizeParamRefs(result.nodes);
    const nodeByKey = new Map(result.nodes.map((n) => [n.id.toLowerCase(), n]));
    result.edges = rawEdges.map((edge, index) => {
      const targetNode = nodeByKey.get(String(edge.to).toLowerCase()) || null;
      return {
        id: "E" + index,
        from: edge.from,
        sourcePin: edge.sourcePin,
        to: edge.to,
        pin: mapLmaPin(targetNode, edge.rawPin),
        inverted: edge.inverted,
        visualCut: edge.visualCut,
        kind: edge.kind
      };
    });
    result.io = discoverLogoIO(result.nodes, result.edges);
    return result;
  }

  function loadLogoProgram(parsedProject) {
    const engine = new PlcSimEngine();
    engine.loadIR(adaptLogoProgram(parsedProject));
    return engine;
  }

  return {
    adaptLogoProgram,
    loadLogoProgram,
    OPCODE_ALIASES,
    normalizeOpcode
  };
});
