(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("../sim_core.js"), require("./adapter_normalize.js"), require("./adapter_graph.js"), require("./adapter_lcd.js"));
  } else {
    root.PlcSimLogoLowering = factory(root.PlcSimCore, root.PlcSimLogoNormalize, root.PlcSimLogoGraph, root.PlcSimLogoLcd);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (core, normalize, graph, lcd) {
  "use strict";
  const PlcSimEngine = core.PlcSimEngine;
  const { normKey, cloneValue, getParam } = core;
  const { normalizeOpcode, mergeMetaParams, keyAddress, kindForOpcode } = normalize;
  const { discoverLogoIO, mapLmaPin, canonicalizeParamRefs } = graph;
  const { logoPostScanHook } = lcd;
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
    // Embedded UDF definition sub-diagrams are skipped when the project also
    // carries real program diagrams; their internals are not part of the scan.
    const hasProgramDiagram = diagrams.some(
      (d) => d && typeof d === "object" && String(d.kind || "").toLowerCase() !== "udf"
    );
    for (const diagram of diagrams) {
      if (!diagram || typeof diagram !== "object") continue;
      if (hasProgramDiagram && String(diagram.kind || "").toLowerCase() === "udf") continue;
      const rawBlocks = Array.isArray(diagram.blocks) ? diagram.blocks : [];
      const idMap = new Map();
      const diagramNodes = [];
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
          if (parsed) {
            if (!Object.prototype.hasOwnProperty.call(params, "address")) {
              params.address = parsed.text;
            }
            opcode = "I";
          }
          // Without a resolvable key address the block stays unsupported so it
          // remains manual-overridable instead of faking a digital input.
        }
        const node = {
          id,
          sourceId: rawId,
          kind: kindForOpcode(opcode),
          op: opcode,
          params,
          inputs: raw.inputs !== undefined ? cloneValue(raw.inputs) : [],
          initialState: raw.initialState && typeof raw.initialState === "object" ? cloneValue(raw.initialState) : null,
          name,
          comment: raw.comment !== undefined && raw.comment !== null ? String(raw.comment) : ""
        };
        result.nodes.push(node);
        diagramNodes.push(node);
        blockIndex++;
      }
      canonicalizeParamRefs(diagramNodes, idMap);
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
    // Native .lld (KOP) diagrams wire the left power rail as an implicit "B000"
    // source that the parser never emits as a block; synthesize it so rung
    // power flows instead of resolving the missing source to false.
    const knownIds = new Set(result.nodes.map((n) => n.id.toLowerCase()));
    for (const edge of rawEdges) {
      const key = String(edge.from).toLowerCase();
      if (knownIds.has(key) || !/^b0+$/.test(key)) continue;
      knownIds.add(key);
      result.nodes.push({
        id: String(edge.from), sourceId: String(edge.from), kind: kindForOpcode("POWER_RAIL"), op: "POWER_RAIL",
        params: {}, inputs: [], initialState: null, name: "L+", comment: ""
      });
    }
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
  return { adaptLogoProgram, loadLogoProgram };
});
