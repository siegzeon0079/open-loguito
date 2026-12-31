(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./core_values.js"),);
  } else {
    root.PlcSimEngineBase = factory(root.PlcSimCoreValues,);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values) {
  "use strict";
  const { BASE_DIGITAL_RANGES, BASE_ANALOG_RANGES } = values;
  class PlcSimEngine {
    constructor(program) {
      this.program = { name: "", kind: "program", hardware: "", blocks: [], connections: [], source: null };
      this.blocks = [];
      this.connections = [];
      this.blocksByKey = new Map();
      this.incomingByKey = new Map();
      this.blockStates = {};
      this.blockOutputs = {};
      this.digital = {};
      this.analog = {};
      this.manualOverrides = {};
      this.runtimeWarnings = [];
      this.loadWarnings = [];
      this.unsupportedBlocks = [];
      this.inputs = [];
      this.outputs = [];
      this.analogs = [];
      this.digitalInputs = [];
      this.digitalOutputs = [];
      this.analogInputs = [];
      this.analogOutputs = [];
      this.unwiredMarkers = [];
      this.entryBlocks = [];
      this.scanOrder = [];
      this.scanCount = 0;
      this.simTimeMs = 0;
      this.hardware = "";
      this.postScanHook = null;
      this.irIo = null;
      this.divZeroValue = 0;
      this._ioRegistry = new Map();
      this._analogMeta = {};
      this._cachedSnapshot = null;
      this._hookPatch = null;
      this._digitalRanges = Object.assign({}, BASE_DIGITAL_RANGES);
      this._analogRanges = Object.assign({}, BASE_ANALOG_RANGES);
      this._digitalInputPrefixes = new Set(["I"]);
      this._digitalOutputPrefixes = new Set(["Q"]);
      this._digitalMarkerPrefixes = new Set(["M"]);
      this._analogInputPrefixes = new Set(["AI"]);
      this._analogOutputPrefixes = new Set(["AQ"]);
      this._analogMarkerPrefixes = new Set(["AM"]);
      this._initRuntime();
      if (program !== undefined && program !== null) {
        if (typeof program !== "object" || (!Array.isArray(program.nodes) && !Array.isArray(program.edges))) {
          throw new TypeError("PlcSimEngine expects a canonical SimProgramIR passed to loadIR(ir)");
        }
        this.loadIR(program);
      }
    }
  }
  return PlcSimEngine;
});
