(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimCoreEngineProgram = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES, normKey, normalizeOpcode, parseDurationMs, asBool, asNumber, cloneValue, normalizeAddress, canonicalDeclaredAddress, parseAddress, getParam, getNumberParam, getTimeParam, ADDRESS_RE, LARGE_SORT_INDEX, PIN_ALIASES, PIN_DEFAULTS, SUPPORTED_OPCODES, DEFAULT_COUNTER_MAX } = values;
  return {
      loadIR(ir) {
        const program = ir && typeof ir === "object" ? ir : {};
        this._configureAddressRanges(program.io || null);
        const result = {
          program: {
            name: String(program.name || ""),
            kind: String(program.kind || "program"),
            hardware: String(program.hardware || (program.meta && program.meta.hardware) || ""),
            blocks: [],
            connections: [],
            source: program
          },
          blocks: [],
          connections: []
        };
        this.hardware = result.program.hardware;
        const rawNodes = Array.isArray(program.nodes) ? program.nodes : [];
        const exactIdMap = new Map();
        const sourceIdMap = new Map();
        for (let index = 0; index < rawNodes.length; index++) {
          const raw = rawNodes[index];
          if (!raw || typeof raw !== "object") continue;
          const rawId = raw.id !== undefined && raw.id !== null && raw.id !== "" ? String(raw.id) : "N" + String(index + 1).padStart(3, "0");
          const id = rawId;
          exactIdMap.set(rawId.toLowerCase(), id);
          if (raw.sourceId !== undefined && raw.sourceId !== null) {
            const sourceKey = String(raw.sourceId).toLowerCase();
            // A sourceId shared by multiple lowered nodes is ambiguous; mark it
            // null so it can never hijack edges belonging to an exact node id.
            if (sourceIdMap.has(sourceKey) && sourceIdMap.get(sourceKey) !== id) {
              sourceIdMap.set(sourceKey, null);
            } else if (!sourceIdMap.has(sourceKey)) {
              sourceIdMap.set(sourceKey, id);
            }
          }
          const op = normalizeOpcode(raw.op !== undefined ? raw.op : (raw.opcode !== undefined ? raw.opcode : raw.kind));
          const params = raw.params && typeof raw.params === "object" ? cloneValue(raw.params) : {};
          result.blocks.push({
            id,
            key: id.toLowerCase(),
            sourceId: raw.sourceId !== undefined && raw.sourceId !== null ? String(raw.sourceId) : rawId,
            kind: raw.kind !== undefined && raw.kind !== null ? String(raw.kind) : "",
            opcode: op,
            name: raw.name !== undefined && raw.name !== null ? String(raw.name) : (params.name !== undefined ? String(params.name) : ""),
            comment: raw.comment !== undefined && raw.comment !== null ? String(raw.comment) : "",
            params,
            inputs: raw.inputs !== undefined ? cloneValue(raw.inputs) : [],
            initialState: raw.initialState && typeof raw.initialState === "object" ? cloneValue(raw.initialState) : null,
            unsupported: raw.unsupported === true,
            index: result.blocks.length
          });
        }
        const resolveNodeId = (value) => {
          if (value === undefined || value === null) return "";
          const raw = String(value).trim();
          if (!raw) return "";
          const key = raw.toLowerCase();
          const exact = exactIdMap.get(key);
          if (exact) return exact;
          const bySource = sourceIdMap.get(key);
          return bySource || raw;
        };
        const rawEdges = Array.isArray(program.edges) ? program.edges : [];
        for (let index = 0; index < rawEdges.length; index++) {
          const edge = rawEdges[index];
          if (!edge || typeof edge !== "object") continue;
          const rawFrom = edge.from !== undefined ? edge.from : (edge.source !== undefined ? edge.source : edge.source_block);
          const rawTo = edge.to !== undefined ? edge.to : (edge.target !== undefined ? edge.target : edge.target_block);
          const from = resolveNodeId(rawFrom);
          const to = resolveNodeId(rawTo);
          if (!from || !to) continue;
          result.connections.push({
            id: edge.id !== undefined && edge.id !== null ? String(edge.id) : "E" + index,
            source_block: from,
            source_pin: String(edge.sourcePin !== undefined ? edge.sourcePin : (edge.source_pin !== undefined ? edge.source_pin : "")),
            target_block: to,
            target_pin: String(edge.pin !== undefined ? edge.pin : (edge.target_pin !== undefined ? edge.target_pin : "")),
            negate: Boolean(edge.inverted !== undefined ? edge.inverted : (edge.negate !== undefined ? edge.negate : edge.invert)),
            is_cut: Boolean(edge.visualCut !== undefined ? edge.visualCut : (edge.isCut !== undefined ? edge.isCut : edge.is_cut)),
            kind: String(edge.kind || "wire"),
            index: result.connections.length
          });
        }
        result.program.blocks = result.blocks;
        result.program.connections = result.connections;
        this.program = result.program;
        this.blocks = result.blocks;
        this.connections = result.connections;
        this.postScanHook = typeof program.postScanHook === "function" ? program.postScanHook : null;
        this.irIo = program.io && typeof program.io === "object" ? program.io : null;
        const divZero = asNumber(program.divZeroValue, 0);
        this.divZeroValue = Number.isFinite(divZero) ? divZero : 0;
        this.blocksByKey = new Map(this.blocks.map((b) => [b.key, b]));
        this.incomingByKey = new Map();
        for (const block of this.blocks) this.incomingByKey.set(block.key, []);
        for (const edge of result.connections) {
          const target = this.blocksByKey.get(String(edge.target_block || "").toLowerCase());
          if (!target) continue;
          const key = target.key;
          if (!this.incomingByKey.has(key)) this.incomingByKey.set(key, []);
          this.incomingByKey.get(key).push(edge);
        }
        this.unsupportedBlocks = [];
        this.loadWarnings = [];
        for (const block of this.blocks) {
          block.unsupported = block.unsupported || !this._isSupportedOpcode(block.opcode);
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
        this._rebuildSnapshotCache();
        return this;
      },
      _isSupportedOpcode(opcode) {
        if (SUPPORTED_OPCODES.has(opcode)) return true;
        const declared = this._resolveIoAddress(opcode);
        if (declared && declared.declared) return true;
        const parsed = parseAddress(opcode);
        return Boolean(parsed && this._isValidIoAddress(parsed));
      },
      _buildScanOrder() {
        const n = this.blocks.length;
        const indexByKey = new Map(this.blocks.map((b, i) => [b.key, i]));
        const indeg = new Array(n).fill(0);
        const outgoing = Array.from({ length: n }, () => []);
        const seenDeps = new Set();
        const addDep = (sourceIndex, targetIndex) => {
          if (sourceIndex === undefined || targetIndex === undefined || sourceIndex === targetIndex) return;
          const key = sourceIndex + "->" + targetIndex;
          if (seenDeps.has(key)) return;
          seenDeps.add(key);
          outgoing[sourceIndex].push(targetIndex);
          indeg[targetIndex]++;
        };
        for (const edge of this.program.connections || []) {
          const sIdx = indexByKey.get(String(edge.source_block || "").toLowerCase());
          const tIdx = indexByKey.get(String(edge.target_block || "").toLowerCase());
          addDep(sIdx, tIdx);
        }

        // Implicit dependencies from block-reference parameters (on/off/v1..v4/[Bxxx]).
        for (let i = 0; i < n; i++) {
          const block = this.blocks[i];
          const params = block.params && typeof block.params === "object" ? block.params : {};
          const refCandidates = [];
          for (const key of ["on", "off", "v1", "v2", "v3", "v4"]) {
            if (Object.prototype.hasOwnProperty.call(params, key)) refCandidates.push(params[key]);
          }
          for (const key of Object.keys(params)) {
            const value = params[key];
            if (typeof value === "string") {
              const bracketRefs = value.match(/\[([A-Za-z][A-Za-z0-9_]*)\]/g) || [];
              for (const ref of bracketRefs) refCandidates.push(ref.slice(1, -1));
            }
          }
          for (const candidate of refCandidates) {
            if (typeof candidate !== "string") continue;
            const refBlock = this._findBlock(candidate.trim());
            if (refBlock) addDep(indexByKey.get(refBlock.key), i);
          }
        }

        // Prior ladder writers feed later contacts reading the same operand.
        const writerAddresses = new Map();
        for (let i = 0; i < n; i++) {
          const block = this.blocks[i];
          const op = block.opcode;
          if (op !== "COIL" && op !== "SET_COIL" && op !== "RESET_COIL" && op !== "ANALOG_COIL" &&
              op !== "Q" && op !== "M" && !this._isAddressOutput(op)) continue;
          const addr = this._addressOfBlock(block);
          if (!addr) continue;
          if (!writerAddresses.has(addr.text)) writerAddresses.set(addr.text, []);
          writerAddresses.get(addr.text).push(i);
        }
        for (let i = 0; i < n; i++) {
          const block = this.blocks[i];
          const op = block.opcode;
          if (op !== "CONTACT" && op !== "NC_CONTACT" && op !== "ANALOG_CONTACT") continue;
          const operand = this._resolveContactOperand(block);
          if (!operand || operand.kind !== "address") continue;
          for (const writerIndex of writerAddresses.get(operand.parsed.text) || []) {
            if (writerIndex < i) addDep(writerIndex, i);
          }
        }

        const isStatefulSource = (index) => {
          const block = this.blocks[index];
          const op = block.opcode;
          if (op === "RS" || op === "SR" || op === "PULSE" || op === "TON" || op === "TOF" || op === "TON/TOF" ||
              op === "TONR" || op === "TP" || op === "WIPE" || op === "APULSE" || op === "SPULSE" ||
              op === "PULSEGEN" || op === "OFF_DELAY_PREWARN" || op === "CTU" || op === "CTD" || op === "CTUD" ||
              op === "HOURS" || op === "FREQ" ||
              op === "Q" || op === "M" || op === "COIL" || op === "SET_COIL" || op === "RESET_COIL") return true;
          const addr = this._addressOfBlock(block);
          return Boolean(addr && this._isAddressOutput(op));
        };
        const remaining = new Set();
        for (let i = 0; i < n; i++) remaining.add(i);
        const order = [];
        while (remaining.size > 0) {
          let chosen = -1;
          for (let i = 0; i < n; i++) {
            if (remaining.has(i) && indeg[i] <= 0) { chosen = i; break; }
          }
          if (chosen < 0) {
            // Prefer breaking feedback arriving from a stateful/memory boundary so
            // combinational readers run first and consume the previous scan state.
            let bestScore = null;
            for (let i = 0; i < n; i++) {
              if (!remaining.has(i)) continue;
              let hasStatefulPred = false;
              for (let j = 0; j < n; j++) {
                if (!remaining.has(j) || j === i) continue;
                if (outgoing[j].indexOf(i) !== -1 && isStatefulSource(j)) { hasStatefulPred = true; break; }
              }
              const score = [indeg[i], hasStatefulPred ? 0 : 1, i];
              if (bestScore === null || score[0] < bestScore[0] ||
                  (score[0] === bestScore[0] && score[1] < bestScore[1]) ||
                  (score[0] === bestScore[0] && score[1] === bestScore[1] && score[2] < bestScore[2])) {
                bestScore = score;
                chosen = i;
              }
            }
            if (chosen >= 0 && indeg[chosen] > 0) indeg[chosen]--;
          }
          if (chosen < 0) break;
          remaining.delete(chosen);
          order.push(this.blocks[chosen].id);
          for (const target of outgoing[chosen]) {
            if (remaining.has(target)) indeg[target]--;
          }
        }
        return order;
      },
  };
});
