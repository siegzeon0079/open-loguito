(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineRuntime = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
      get warnings() {
        return this.loadWarnings.concat(this.runtimeWarnings);
      },
      reset() {
        this._initRuntime();
        this._rebuildSnapshotCache();
        return this;
      },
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
      },
      setManualOverride(blockId, value) {
        const block = this._findBlock(blockId);
        const key = block ? block.id : String(blockId);
        this.manualOverrides[key] = value;
        this.blockOutputs[key] = value;
        this._rebuildSnapshotCache();
        return this;
      },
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
      },
      _findBlock(blockId) {
        if (blockId === null || blockId === undefined) return null;
        return this.blocksByKey.get(String(blockId).trim().toLowerCase()) || null;
      },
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
            } else if (pin === "OT" || pin === "MN" || pin === "MI") {
              const timeKey = pin.toLowerCase() + "Ms";
              if (typeof st[timeKey] === "number") return st[timeKey];
            } else if (pin === "FREQ" || pin === "FA") {
              if (typeof st.freq === "number") return st.freq;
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
      },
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
      },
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
      },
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
      },
      _pinValue(pins, names, fallback) {
        for (const name of names) {
          const key = normKey(name);
          if (Object.prototype.hasOwnProperty.call(pins.byPin, key)) return pins.byPin[key];
        }
        return fallback;
      },
      _hasPin(pins, names) {
        for (const name of names) {
          if (Object.prototype.hasOwnProperty.call(pins.byPin, normKey(name))) return true;
        }
        return false;
      },
      _isAnalogOpcode(op) {
        return op === "AMPLIFIER" || op === "AMUX" || op === "AMATH" || op === "AI" || op === "AQ" || op === "AM" ||
          op === "ANALOG_CONTACT" || op === "ANALOG_COIL";
      },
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
      },
  };
});
