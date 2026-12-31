/* Vendor-agnostic simulator panel facade; preserve classic globals and CommonJS/ESM named imports. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./sim/panel_base.js"), require("./sim/panel_transport.js"), require("./sim/panel_controls.js"), require("./sim/panel_refresh.js"));
    module.exports.SimPanel = module.exports.SimPanel;
    module.exports.createSimPanel = module.exports.createSimPanel;
    module.exports.SCAN_INTERVAL_MS = module.exports.SCAN_INTERVAL_MS;
    module.exports.DEFAULT_I18N = module.exports.DEFAULT_I18N;
  } else {
    const api = factory(root.PlcSimPanelBase, root.PlcSimPanelTransport, root.PlcSimPanelControls, root.PlcSimPanelRefresh);
    root.SimPanel = api;
    root.createSimPanel = api.createSimPanel;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (base, transport, controls, refresh) {
  "use strict";
  const SimPanel = base.SimPanel;
  for (const mixin of [transport, controls, refresh]) {
    Object.defineProperties(SimPanel.prototype, Object.getOwnPropertyDescriptors(mixin));
  }
  function createSimPanel(options) { return new SimPanel(options); }
  return { SimPanel, createSimPanel, SCAN_INTERVAL_MS: base.SCAN_INTERVAL_MS, DEFAULT_I18N: base.DEFAULT_I18N };
});
