/* LOGO!-specific facade; retains postScanHook and historical globals and Node named imports. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    const coreApi = require("./sim_core.js");
    module.exports = factory(coreApi, require("./sim/adapter_normalize.js"), require("./sim/adapter_graph.js"), require("./sim/adapter_lcd.js"), require("./sim/adapter_lowering.js"));
    module.exports.adaptLogoProgram = module.exports.adaptLogoProgram;
    module.exports.loadLogoProgram = module.exports.loadLogoProgram;
    module.exports.rtfToLines = module.exports.rtfToLines;
    module.exports.OPCODE_ALIASES = module.exports.OPCODE_ALIASES;
    module.exports.normalizeOpcode = module.exports.normalizeOpcode;
    module.exports.PlcSimEngine = coreApi.PlcSimEngine;
  } else {
    const coreApi = root.PlcSimCore || {};
    const api = factory(coreApi, root.PlcSimLogoNormalize, root.PlcSimLogoGraph, root.PlcSimLogoLcd, root.PlcSimLogoLowering);
    root.OpenLoguitoSim = Object.assign({}, coreApi, api);
    root.loadLogoProgram = api.loadLogoProgram;
    root.SimAdapterLogo = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (core, normalize, graph, lcd, lowering) {
  "use strict";
  return Object.assign({}, lowering, {
    rtfToLines: normalize.rtfToLines,
    OPCODE_ALIASES: normalize.OPCODE_ALIASES,
    normalizeOpcode: normalize.normalizeOpcode
  });
});
