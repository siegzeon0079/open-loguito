(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineScan = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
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
      },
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
        if (op === "HOURS") return this._evalHoursCounter(block, state, dtMs);
        if (op === "FREQ") return this._evalThresholdTrigger(block, state, dtMs);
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
      },
      _evalAnd(block, negate) {
        const vals = this._gateValues(block, this._resolveEdges(block));
        let out;
        if (vals.length === 0) out = false;
        else out = vals.every((v) => v);
        return negate ? !out : out;
      },
      _evalAndEdge(block, state, negate) {
        const andVal = this._evalAnd(block, false);
        const current = negate ? !andVal : andVal;
        const previous = Boolean(state.prevIn);
        const out = current && !previous;
        state.prevIn = current;
        state.q = out;
        return out;
      },
      _evalOr(block, negate) {
        const vals = this._gateValues(block, this._resolveEdges(block));
        const out = vals.some((v) => v);
        return negate ? !out : out;
      },
      _evalXor(block) {
        const vals = this._gateValues(block, this._resolveEdges(block));
        let parity = false;
        for (const v of vals) if (v) parity = !parity;
        return parity;
      },
      _evalNot(block) {
        const vals = this._gateValues(block, this._resolveEdges(block));
        return vals.length === 0 ? true : !vals[0];
      },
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
      },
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
      },
      _evalTrigger(block, state, falling) {
        const pins = this._buildPins(block, this._resolveEdges(block));
        const input = asBool(this._pinValue(pins, ["IN", "CLK", "TRG"], false));
        const prev = Boolean(state.prevIn);
        const out = falling ? (prev && !input) : (input && !prev);
        state.prevIn = input;
        state.q = out;
        return out;
      },
  };
});
