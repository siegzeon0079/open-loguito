/* Vendor-agnostic simulator facade. The core accepts postScanHook and supports MOVE, SET_COIL and RESET_COIL. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(
      require("./sim/core_values.js"), require("./sim/core_engine_base.js"),
      require("./sim/core_engine_addresses.js"), require("./sim/core_engine_program.js"),
      require("./sim/core_engine_discovery.js"), require("./sim/core_engine_runtime.js"),
      require("./sim/core_engine_scan.js"), require("./sim/core_engine_timers.js"),
      require("./sim/core_engine_counters.js"),
      require("./sim/core_engine_analog.js"), require("./sim/core_engine_io.js"),
      require("./sim/core_engine_snapshot.js"), require("./sim/core_math.js")
    );
    module.exports.PlcSimEngine = module.exports.PlcSimEngine;
    module.exports.loadIR = module.exports.loadIR;
    module.exports.parseDurationMs = module.exports.parseDurationMs;
    module.exports.evaluateMathFormula = module.exports.evaluateMathFormula;
    module.exports.SUPPORTED_OPCODES = module.exports.SUPPORTED_OPCODES;
    module.exports.normKey = module.exports.normKey;
    module.exports.normalizeAddress = module.exports.normalizeAddress;
    module.exports.normalizeOpcode = module.exports.normalizeOpcode;
    module.exports.parseAddress = module.exports.parseAddress;
    module.exports.asBool = module.exports.asBool;
    module.exports.asNumber = module.exports.asNumber;
    module.exports.cloneValue = module.exports.cloneValue;
    module.exports.getParam = module.exports.getParam;
    module.exports.getNumberParam = module.exports.getNumberParam;
    module.exports.getTimeParam = module.exports.getTimeParam;
  } else {
    const api = factory(root.PlcSimCoreValues, root.PlcSimEngineBase, root.PlcSimCoreEngineAddresses,
      root.PlcSimCoreEngineProgram, root.PlcSimCoreEngineDiscovery, root.PlcSimCoreEngineRuntime,
      root.PlcSimCoreEngineScan, root.PlcSimCoreEngineTimers, root.PlcSimCoreEngineCounters,
      root.PlcSimCoreEngineAnalog,
      root.PlcSimCoreEngineIo, root.PlcSimCoreEngineSnapshot, root.PlcSimMath);
    root.PlcSimCore = api;
    root.PlcSimEngine = api.PlcSimEngine;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (values, Engine, addresses, program, discovery, runtime, scan, timers, counters, analog, io, snapshot, math) {
  "use strict";
  for (const mixin of [addresses, program, discovery, runtime, scan, timers, counters, analog, io, snapshot]) {
    Object.defineProperties(Engine.prototype, Object.getOwnPropertyDescriptors(mixin));
  }
  function loadIR(ir) {
    const engine = new Engine();
    engine.loadIR(ir);
    return engine;
  }
  return {
    PlcSimEngine: Engine,
    loadIR,
    parseDurationMs: values.parseDurationMs,
    evaluateMathFormula: math.evaluateMathFormula,
    SUPPORTED_OPCODES: values.SUPPORTED_OPCODES,
    normKey: values.normKey,
    normalizeAddress: values.normalizeAddress,
    normalizeOpcode: values.normalizeOpcode,
    parseAddress: values.parseAddress,
    asBool: values.asBool,
    asNumber: values.asNumber,
    cloneValue: values.cloneValue,
    getParam: values.getParam,
    getNumberParam: values.getNumberParam,
    getTimeParam: values.getTimeParam
  };
});
