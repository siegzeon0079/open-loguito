(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineAddresses = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, parseHoursMinutesMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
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
      },
      _resolveIoAddress(addr) {
        if (addr === null || addr === undefined) return null;
        const raw = String(addr).trim().replace(/\s+/g, "");
        if (!raw) return null;
        const declared = this._ioRegistry.get(raw.toLowerCase());
        if (declared) return declared;
        const parsed = parseAddress(raw);
        return this._isValidIoAddress(parsed) ? parsed : null;
      },
      _addressIsAnalog(addr) {
        if (!addr) return false;
        if (addr.declared) return Boolean(addr.analog);
        return this._isAnalogPrefix(addr.prefix);
      },
      _isValidIoAddress(parsed) {
        if (!parsed) return false;
        if (Object.prototype.hasOwnProperty.call(this._digitalRanges, parsed.prefix)) {
          return parsed.number >= 1 && parsed.number <= this._digitalRanges[parsed.prefix];
        }
        if (Object.prototype.hasOwnProperty.call(this._analogRanges, parsed.prefix)) {
          return parsed.number >= 1 && parsed.number <= this._analogRanges[parsed.prefix];
        }
        return false;
      },
      _isAnalogPrefix(prefix) {
        return Object.prototype.hasOwnProperty.call(this._analogRanges, prefix);
      },
      _isDigitalPrefix(prefix) {
        return Object.prototype.hasOwnProperty.call(this._digitalRanges, prefix);
      },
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
      },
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
      },
      _initialBlockState(block) {
        const op = block.opcode;
        let state;
        if (op === "TON" || op === "TOF" || op === "TON/TOF" || op === "TONR" || op === "TP" || op === "WIPE" ||
            op === "APULSE" || op === "SPULSE" || op === "PULSEGEN" || op === "OFF_DELAY_PREWARN") {
          state = { etMs: 0, q: false, prevIn: false, phase: "idle", active: false };
        } else if (op === "CTU" || op === "CTD" || op === "CTUD") {
          const start = Math.round(getNumberParam(block, ["start", "start_value", "startValue", "initial"], 0));
          state = { count: start, q: false, prevCnt: false, prevCu: false, prevCd: false, prevInput: false };
        } else if (op === "HOURS") {
          const maintenance = getParam(block, ["maint", "maintenance", "mi", "MI"], 0);
          const operating = getParam(block, ["operating", "ot", "OT"], undefined);
          const start = getParam(block, ["start", "start_value", "startValue", "initial"], 0);
          const miMs = parseHoursMinutesMs(maintenance);
          const otMs = parseHoursMinutesMs(operating === undefined ? start : operating);
          state = { otMs, mnMs: Math.max(0, miMs - otMs), miMs, q: false };
        } else if (op === "FREQ") {
          state = { windowElapsedMs: 0, windowPulses: 0, freq: 0, prevFre: false, q: false };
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
      },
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
      },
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
      },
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
      },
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
      },
  };
});
