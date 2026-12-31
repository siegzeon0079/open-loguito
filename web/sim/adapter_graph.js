(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("../sim_core.js"), require("./adapter_normalize.js"));
  } else {
    root.PlcSimLogoGraph = factory(root.PlcSimCore, root.PlcSimLogoNormalize);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (core, normalize) {
  "use strict";
  const normKey = core.normKey;
  const parseAddress = core.parseAddress;
  const { LOGO_DIGITAL_RANGES, LOGO_ANALOG_RANGES, isValidLogoAddress, nodeAddress, isSupportedLogoOpcode } = normalize;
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
      if (parsed.prefix === "I" || parsed.prefix === "C" || parsed.prefix === "F" || parsed.prefix === "IN") {
        digitalInputs.add(parsed.text);
        inputs.add(parsed.text);
      } else if (parsed.prefix === "Q" || parsed.prefix === "OUT") {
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
        digital: { C: LOGO_DIGITAL_RANGES.C, F: LOGO_DIGITAL_RANGES.F, IN: LOGO_DIGITAL_RANGES.IN, OUT: LOGO_DIGITAL_RANGES.OUT },
        digitalInputPrefixes: ["C", "F", "IN"],
        digitalOutputPrefixes: ["OUT"]
      }
    };
  }

  // LOGO! .lma / .lsc numeric connector indexes -> canonical pin names, per opcode.
  const LMA_NUMERIC_PIN_TABLES = {
    CTUD: ["R", "CU", "DIR"],
    CTU: ["R", "CU"],
    HOURS: ["R", "EN", "RAL"],
    FREQ: ["FRE"],
    TOF: ["IN", "R"],
    TONR: ["IN", "R"],
    WIPE: ["IN", "R"],
    OFF_DELAY_PREWARN: ["IN", "R"],
    RS: ["S", "R"],
    SR: ["S", "R"],
    PULSE: ["IN", "R"],
    AMUX: ["EN", "S1", "S2"]
  };

  function mapLmaPin(targetNode, rawPin) {
    const raw = normKey(rawPin);
    if (/^\d+$/.test(raw) && targetNode) {
      const pins = LMA_NUMERIC_PIN_TABLES[targetNode.op];
      if (pins) {
        const idx = Number(raw);
        if (idx < pins.length) return pins[idx];
      }
    }
    return String(rawPin);
  }

  // Reference-capable parameter keys only. Message text, comments and other
  // literal strings must never be rewritten into block ids.
  const REF_PARAM_KEYS = ["on", "off", "v1", "v2", "v3", "v4", "sp", "kc"];

  // Resolve parameter block references against a single diagram's own id map,
  // so a renamed duplicate (B001_2) in another diagram never hijacks refs.
  function canonicalizeParamRefs(nodes, idMap) {
    if (!Array.isArray(nodes) || !idMap || idMap.size === 0) return;
    const resolveRef = (value) => {
      if (typeof value !== "string") return value;
      const trimmed = value.trim();
      if (!trimmed) return value;
      const exact = idMap.get(trimmed.toLowerCase());
      if (exact) return exact;
      const bracket = /^\[([A-Za-z][A-Za-z0-9_]*)\]$/.exec(trimmed);
      if (bracket) {
        const inner = idMap.get(bracket[1].toLowerCase());
        if (inner) return "[" + inner + "]";
      }
      return value;
    };
    for (const node of nodes) {
      const params = node.params && typeof node.params === "object" ? node.params : null;
      if (!params) continue;
      for (const key of REF_PARAM_KEYS) {
        if (!Object.prototype.hasOwnProperty.call(params, key)) continue;
        const value = params[key];
        if (typeof value === "string") {
          params[key] = resolveRef(value);
        } else if (Array.isArray(value)) {
          params[key] = value.map(resolveRef);
        }
      }
    }
  }

  return { discoverLogoIO, LMA_NUMERIC_PIN_TABLES, mapLmaPin, REF_PARAM_KEYS, canonicalizeParamRefs };
});
