(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineIo = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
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
      },
      _evalSetResetCoil(block, state, op) {
        const resolved = this._resolveEdges(block);
        const input = resolved.length === 0 ? false : resolved.some((item) => asBool(item.value));
        state.active = input;
        if (op === "SET_COIL" && input) state.q = true;
        if (op === "RESET_COIL" && input) state.q = false;
        return state.q;
      },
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
      },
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
      },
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
      },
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
      },
      _evalSink(block) {
        const resolved = this._resolveEdges(block);
        return resolved.length > 0 ? asBool(resolved[0].value) : false;
      },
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
      },
  };
});
