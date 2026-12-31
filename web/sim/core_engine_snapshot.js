(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineSnapshot = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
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
      },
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
      },
      getSnapshot() {
        if (!this._cachedSnapshot) this._rebuildSnapshotCache();
        return cloneValue(this._cachedSnapshot);
      },
  };
});
