(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineDiscovery = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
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
      },
  };
});
