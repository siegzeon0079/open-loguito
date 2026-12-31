(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory();
  } else {
    root.PlcSimPanelBase = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  const SCAN_INTERVAL_MS = 50;

  const ANALOG_UNSUPPORTED_OPS = new Set();

  const DEFAULT_I18N = {
    en: {
      simToggle: "Simulate",
      simRun: "Run",
      simPause: "Pause",
      simStep: "Step",
      simReset: "Reset",
      simPaused: "PAUSED",
      simRunning: "RUNNING",
      simScans: "Scans",
      simTime: "Time",
      simInputs: "Digital Inputs",
      simMarkers: "Markers / Flags",
      simAnalogs: "Analog Inputs",
      simOutputs: "Outputs",
      simOverrides: "Manual Overrides",
      simLcd: "LCD Preview",
      simEmpty: "No executable logic blocks in this archive.",
      simIdleLcd: "RUN · NO ACTIVE MSG"
    },
    es: {
      simToggle: "Simular",
      simRun: "Ejecutar",
      simPause: "Pausar",
      simStep: "Paso",
      simReset: "Reiniciar",
      simPaused: "PAUSADO",
      simRunning: "EN MARCHA",
      simScans: "Ciclos",
      simTime: "Tiempo",
      simInputs: "Entradas Digitales",
      simMarkers: "Marcas / Banderas",
      simAnalogs: "Entradas Analógicas",
      simOutputs: "Salidas",
      simOverrides: "Forzado Manual",
      simLcd: "Vista LCD",
      simEmpty: "Sin bloques lógicos ejecutables en este archivo.",
      simIdleLcd: "RUN · SIN MENSAJE"
    }
  };

  function isOutputEnergized(val) {
    if (typeof val === "number") return Number.isFinite(val) && val !== 0;
    return Boolean(val);
  }

  function asPanelNumber(val, fallback) {
    const n = Number(val);
    return Number.isFinite(n) ? n : fallback;
  }
  class SimPanel {
    constructor(options) {
      this.options = options || {};
      this.doc = this.options.document || (typeof document !== "undefined" ? document : null);
      this.root = this.options.root || (this.doc && this.doc.documentElement) || null;
      this.lang = this.options.lang || (this.root && this.root.lang) || "en";
      this.i18nOverrides = this.options.i18n || {};
      this.engineFactory = this.options.createEngine || this.options.engineFactory || function () { return null; };
      this.onHighlightDiagram = typeof this.options.onHighlightDiagram === "function" ? this.options.onHighlightDiagram : null;
      this.onCustomView = typeof this.options.onCustomView === "function" ? this.options.onCustomView : null;
      this.analogUnsupportedOps = this.options.analogUnsupportedOps instanceof Set
        ? this.options.analogUnsupportedOps
        : ANALOG_UNSUPPORTED_OPS;
      const scanInterval = Number(this.options.scanIntervalMs);
      this.scanIntervalMs = Number.isFinite(scanInterval) && scanInterval > 0 ? scanInterval : SCAN_INTERVAL_MS;
      this._analogReadouts = new Map();

      const doc = this.doc;
      this.elements = {
        btnSimToggle: doc ? doc.getElementById("btn-sim-toggle") : null,
        simPanel: doc ? doc.getElementById("sim-panel") : null,
        simStateBadge: doc ? doc.getElementById("sim-state-badge") : null,
        btnSimRun: doc ? doc.getElementById("btn-sim-run") : null,
        btnSimStep: doc ? doc.getElementById("btn-sim-step") : null,
        btnSimReset: doc ? doc.getElementById("btn-sim-reset") : null,
        lblSimScans: doc ? doc.getElementById("lbl-sim-scans") : null,
        lblSimTime: doc ? doc.getElementById("lbl-sim-time") : null,
        simScanCountEl: doc ? doc.getElementById("sim-scan-count") : null,
        simTimeMsEl: doc ? doc.getElementById("sim-time-ms") : null,
        simBodyEl: doc ? doc.getElementById("sim-body") : null
      };

      this.active = false;
      this.running = false;
      this.intervalId = null;
      this.engine = null;
      this._bindEvents();
      this._pageHideHandler = () => this.stopTimer();
      const win = this.options.window || (typeof window !== "undefined" ? window : null);
      if (win && typeof win.addEventListener === "function") {
        win.addEventListener("pagehide", this._pageHideHandler);
      }
      this._syncTransportUi();
    }
  }
  return { SimPanel, SCAN_INTERVAL_MS, DEFAULT_I18N, ANALOG_UNSUPPORTED_OPS, isOutputEnergized, asPanelNumber };
});
