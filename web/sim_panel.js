/* Reusable ISA-101.01 Simulate UI controller (zero dependencies, zero vendor logic).
 * Owns the collapsible Simulate bar, scan loop, controls and manual overrides.
 * Diagram highlighting and inspector-specific custom views are delegated through
 * onHighlightDiagram(snapshot) and onCustomView(snapshot).
 */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module && module.exports) {
    module.exports = api;
    module.exports.SimPanel = api.SimPanel;
    module.exports.createSimPanel = api.createSimPanel;
    module.exports.SCAN_INTERVAL_MS = api.SCAN_INTERVAL_MS;
    module.exports.DEFAULT_I18N = api.DEFAULT_I18N;
  } else {
    root.SimPanel = api;
    root.createSimPanel = api.createSimPanel;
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

    getStrings(lang) {
      const code = lang || this.lang || (this.root && this.root.lang) || "en";
      const base = DEFAULT_I18N[code] || DEFAULT_I18N.en;
      const override = this.i18nOverrides[code] || {};
      return Object.assign({}, base, override);
    }

    setLang(lang) {
      this.lang = lang || "en";
      this._syncTransportUi();
      if (this.active) this.refresh();
      return this;
    }

    _bindEvents() {
      const el = this.elements;
      if (el.btnSimToggle) {
        el.btnSimToggle.addEventListener("click", () => {
          if (this.active) this.deactivate();
          else this.activate();
        });
      }
      if (el.btnSimRun) {
        el.btnSimRun.addEventListener("click", () => {
          if (!this.active || !this.engine || !Array.isArray(this.engine.blocks) || this.engine.blocks.length === 0) return;
          if (this.running) {
            this.stopTimer();
            return;
          }
          this.running = true;
          this._syncTransportUi();
          this.intervalId = setInterval(() => {
            if (!this.active || !this.engine) {
              this.stopTimer();
              return;
            }
            const snap = this.engine.step(this.scanIntervalMs);
            this.refresh(snap);
          }, this.scanIntervalMs);
        });
      }
      if (el.btnSimStep) {
        el.btnSimStep.addEventListener("click", () => {
          if (!this.active || !this.engine || !Array.isArray(this.engine.blocks) || this.engine.blocks.length === 0) return;
          this.stopTimer();
          const snap = this.engine.step(this.scanIntervalMs);
          this.refresh(snap);
        });
      }
      if (el.btnSimReset) {
        el.btnSimReset.addEventListener("click", () => {
          if (!this.active || !this.engine) return;
          this.stopTimer();
          this.engine.reset();
          this.refresh();
        });
      }
    }

    _syncTransportUi() {
      const el = this.elements;
      const t = this.getStrings();
      if (el.btnSimToggle) {
        el.btnSimToggle.textContent = t.simToggle;
        el.btnSimToggle.classList.toggle("active", this.active);
        el.btnSimToggle.setAttribute("aria-pressed", this.active ? "true" : "false");
      }
      if (el.simStateBadge) {
        el.simStateBadge.textContent = this.running ? t.simRunning : t.simPaused;
        el.simStateBadge.classList.toggle("running", this.running);
      }
      if (el.btnSimRun) {
        el.btnSimRun.textContent = this.running ? t.simPause : t.simRun;
        const hasBlocks = Boolean(this.engine && Array.isArray(this.engine.blocks) && this.engine.blocks.length > 0);
        el.btnSimRun.disabled = !hasBlocks;
        if (el.btnSimStep) el.btnSimStep.disabled = !hasBlocks;
        if (el.btnSimReset) el.btnSimReset.disabled = !hasBlocks;
      }
      if (el.btnSimStep) el.btnSimStep.textContent = t.simStep;
      if (el.btnSimReset) el.btnSimReset.textContent = t.simReset;
      if (el.lblSimScans) el.lblSimScans.textContent = t.simScans;
      if (el.lblSimTime) el.lblSimTime.textContent = t.simTime;
    }

    stopTimer() {
      if (this.intervalId !== null) {
        clearInterval(this.intervalId);
        this.intervalId = null;
      }
      this.running = false;
      this._syncTransportUi();
      return this;
    }

    activate() {
      this.active = true;
      if (this.elements.simPanel) this.elements.simPanel.hidden = false;
      this.stopTimer();
      this.engine = null;
      try {
        this.engine = this.engineFactory() || null;
      } catch (_) {
        this.engine = null;
      }
      this._buildControls();
      this.refresh();
      return this;
    }

    deactivate() {
      this.stopTimer();
      this.active = false;
      if (this.engine) this.engine.reset();
      this.engine = null;
      if (this.elements.simPanel) this.elements.simPanel.hidden = true;
      if (this.elements.simBodyEl) this.elements.simBodyEl.innerHTML = "";
      if (this.elements.simScanCountEl) this.elements.simScanCountEl.textContent = "0";
      if (this.elements.simTimeMsEl) this.elements.simTimeMsEl.textContent = "0 ms";
      if (this.onHighlightDiagram) this.onHighlightDiagram(null);
      if (this.onCustomView) this.onCustomView(null);
      this._syncTransportUi();
      return this;
    }

    isActive() {
      return this.active;
    }

    getEngine() {
      return this.engine;
    }

    getSnapshot(snapshotArg) {
      if (snapshotArg) return snapshotArg;
      return this.engine ? this.engine.getSnapshot() : null;
    }

    _buildControls() {
      const simBodyEl = this.elements.simBodyEl;
      const doc = this.doc;
      if (!simBodyEl || !doc) return;
      const simEngine = this.engine;
      const t = this.getStrings();
      simBodyEl.innerHTML = "";

      if (!simEngine || !Array.isArray(simEngine.blocks) || simEngine.blocks.length === 0) {
        const empty = doc.createElement("div");
        empty.className = "sim-empty";
        empty.id = "sim-empty-msg";
        empty.textContent = t.simEmpty;
        simBodyEl.appendChild(empty);
        return;
      }

      const snap = simEngine.getSnapshot();
      const blockById = new Map(simEngine.blocks.map((b) => [b.id, b]));
      this._analogReadouts = new Map();

      const makeGroup = (titleKey, id) => {
        const grp = doc.createElement("div");
        grp.className = "sim-group";
        if (id) grp.id = id;
        const hdr = doc.createElement("div");
        hdr.className = "sim-group-title";
        hdr.setAttribute("data-sim-i18n", titleKey);
        hdr.textContent = t[titleKey] || titleKey;
        const items = doc.createElement("div");
        items.className = "sim-items";
        grp.appendChild(hdr);
        grp.appendChild(items);
        simBodyEl.appendChild(grp);
        return items;
      };

      // 1. Digital inputs
      if (snap.digitalInputs.length > 0) {
        const items = makeGroup("simInputs", "sim-group-inputs");
        for (const addr of snap.digitalInputs) {
          const btn = doc.createElement("button");
          btn.type = "button";
          btn.className = "sim-in-btn";
          btn.setAttribute("data-sim-input", addr);
          btn.setAttribute("aria-pressed", "false");
          const blk = simEngine.blocks.find((b) => b.id.toUpperCase() === addr || b.name.toUpperCase() === addr);
          if (blk && blk.name && blk.name.toUpperCase() !== addr) {
            btn.title = `${addr} · ${blk.name}`;
          }
          btn.textContent = `${addr}: 0`;
          btn.addEventListener("click", () => {
            if (!this.engine) return;
            const next = !Boolean(this.engine.digital[addr]);
            this.engine.setInput(addr, next);
            this.refresh();
          });
          items.appendChild(btn);
        }
      }

      // 2. Unwired markers / backlight flags
      if (snap.unwiredMarkers.length > 0) {
        const items = makeGroup("simMarkers", "sim-group-markers");
        for (const addr of snap.unwiredMarkers) {
          const btn = doc.createElement("button");
          btn.type = "button";
          btn.className = "sim-in-btn";
          btn.setAttribute("data-sim-input", addr);
          btn.setAttribute("aria-pressed", "false");
          const blk = blockById.get(addr);
          if (blk && blk.name) btn.title = `${addr} · ${blk.name}`;
          btn.textContent = `${addr}: 0`;
          btn.addEventListener("click", () => {
            if (!this.engine) return;
            const next = !Boolean(this.engine.digital[addr]);
            this.engine.setInput(addr, next);
            this.refresh();
          });
          items.appendChild(btn);
        }
      }

      // 3. Analog inputs
      if (snap.analogInputs.length > 0) {
        const items = makeGroup("simAnalogs", "sim-group-analogs");
        const analogMeta = (snap.io && snap.io.analogMeta && typeof snap.io.analogMeta === "object")
          ? snap.io.analogMeta
          : {};
        for (const rawAddr of snap.analogInputs) {
          const addr = String(rawAddr);
          const meta = analogMeta[addr] && typeof analogMeta[addr] === "object" ? analogMeta[addr] : {};
          const min = Number.isFinite(Number(meta.min)) ? Number(meta.min) : 0;
          const max = Number.isFinite(Number(meta.max)) ? Number(meta.max) : 1000;
          const step = Number.isFinite(Number(meta.step)) && Number(meta.step) > 0 ? Number(meta.step) : 1;
          const rawValue = snap.analog[addr] !== undefined ? snap.analog[addr] : 0;
          const clamped = Math.min(max, Math.max(min, asPanelNumber(rawValue, min)));
          const wrap = doc.createElement("label");
          wrap.className = "sim-ai-item mono";
          const lbl = doc.createElement("span");
          lbl.textContent = addr;
          const slider = doc.createElement("input");
          slider.type = "range";
          slider.min = String(min);
          slider.max = String(max);
          slider.step = String(step);
          slider.value = String(clamped);
          slider.className = "sim-ai-slider";
          slider.setAttribute("data-sim-ai", addr);
          const valSpan = doc.createElement("span");
          valSpan.className = "sim-ai-val mono num";
          valSpan.setAttribute("data-sim-ai-val", addr);
          valSpan.textContent = String(snap.analog[addr] !== undefined ? snap.analog[addr] : 0);
          this._analogReadouts.set(addr, valSpan);
          slider.addEventListener("input", () => {
            if (!this.engine) return;
            const v = Number(slider.value) || 0;
            valSpan.textContent = String(v);
            this.engine.setInput(addr, v);
            this.refresh();
          });
          wrap.appendChild(lbl);
          wrap.appendChild(slider);
          wrap.appendChild(valSpan);
          items.appendChild(wrap);
        }
      }

      // 4. Outputs (or stage monitor outputs when no terminal outputs exist)
      const hasTerminalOutputs = snap.digitalOutputs.length > 0 || snap.analogOutputs.length > 0;
      const stageMonitorBlocks = !hasTerminalOutputs
        ? simEngine.blocks
            .filter((b) => !b.unsupported && b.opcode !== "M" && b.opcode !== "POWER_RAIL" && b.opcode !== "HI" && b.opcode !== "LO")
            .slice(0, 6)
        : [];
      if (hasTerminalOutputs || stageMonitorBlocks.length > 0) {
        const items = makeGroup("simOutputs", "sim-group-outputs");
        for (const addr of snap.digitalOutputs) {
          const pill = doc.createElement("span");
          pill.className = "sim-out-pill";
          pill.setAttribute("data-sim-output", addr);
          pill.textContent = `${addr}: 0`;
          items.appendChild(pill);
        }
        for (const addr of snap.analogOutputs) {
          const pill = doc.createElement("span");
          pill.className = "sim-out-pill";
          pill.setAttribute("data-sim-analog-output", addr);
          pill.textContent = `${addr}: 0`;
          items.appendChild(pill);
        }
        for (const blk of stageMonitorBlocks) {
          const pill = doc.createElement("span");
          pill.className = "sim-out-pill";
          pill.setAttribute("data-sim-block-output", blk.id);
          if (blk.name) pill.title = `${blk.id} (${blk.opcode}) · ${blk.name}`;
          pill.textContent = `${blk.id}: 0`;
          items.appendChild(pill);
        }
      }

      // 5. Manual overrides
      const overrideTargets = [];
      const seenOvr = new Set();
      for (const id of snap.unsupportedBlocks) {
        const blk = blockById.get(id);
        if (blk && !seenOvr.has(id)) {
          seenOvr.add(id);
          overrideTargets.push(blk);
        }
      }
      if (snap.digitalInputs.length === 0) {
        for (const id of snap.entryBlocks) {
          const blk = blockById.get(id);
          if (blk && !seenOvr.has(id)) {
            seenOvr.add(id);
            overrideTargets.push(blk);
          }
        }
        for (const edge of simEngine.program.connections || []) {
          const dst = blockById.get(edge.target_block);
          const src = blockById.get(edge.source_block);
          if (dst && dst.opcode === "MSG" && src && !seenOvr.has(src.id)) {
            seenOvr.add(src.id);
            overrideTargets.push(src);
          }
        }
      }

      if (overrideTargets.length > 0) {
        const items = makeGroup("simOverrides", "sim-group-overrides");
        for (const blk of overrideTargets) {
          const isAnalogOvr = this.analogUnsupportedOps.has(blk.opcode);
          if (isAnalogOvr) {
            const box = doc.createElement("div");
            box.className = "sim-ovr-analog mono";
            box.setAttribute("data-sim-override-box", blk.id);
            const toggleBtn = doc.createElement("button");
            toggleBtn.type = "button";
            toggleBtn.className = "sim-ovr-btn";
            toggleBtn.style.height = "19px";
            toggleBtn.style.padding = "0 6px";
            toggleBtn.style.border = "0";
            toggleBtn.setAttribute("data-sim-override", blk.id);
            toggleBtn.textContent = `${blk.id}·${blk.opcode}`;
            if (blk.name) toggleBtn.title = `${blk.id} (${blk.opcode}) · ${blk.name}`;

            const defaultNum = blk.params && typeof blk.params.sp === "number" ? blk.params.sp : 0;
            const numInput = doc.createElement("input");
            numInput.type = "number";
            numInput.step = "1";
            numInput.value = String(defaultNum);
            numInput.className = "sim-ovr-num mono num";
            numInput.setAttribute("data-sim-override-num", blk.id);
            numInput.setAttribute("aria-label", `${blk.id} manual value`);

            toggleBtn.addEventListener("click", () => {
              if (!this.engine) return;
              if (Object.prototype.hasOwnProperty.call(this.engine.manualOverrides, blk.id)) {
                this.engine.clearManualOverride(blk.id);
              } else {
                this.engine.setManualOverride(blk.id, Number(numInput.value) || 0);
              }
              this.refresh();
            });
            numInput.addEventListener("input", () => {
              if (!this.engine) return;
              this.engine.setManualOverride(blk.id, Number(numInput.value) || 0);
              this.refresh();
            });

            box.appendChild(toggleBtn);
            box.appendChild(numInput);
            items.appendChild(box);
          } else {
            const btn = doc.createElement("button");
            btn.type = "button";
            btn.className = "sim-ovr-btn";
            btn.setAttribute("data-sim-override", blk.id);
            btn.setAttribute("aria-pressed", "false");
            if (blk.name) btn.title = `${blk.id} (${blk.opcode}) · ${blk.name}`;
            btn.textContent = `${blk.id}·${blk.opcode}: 0`;
            btn.addEventListener("click", () => {
              if (!this.engine) return;
              const cur = Object.prototype.hasOwnProperty.call(this.engine.manualOverrides, blk.id)
                ? Boolean(this.engine.manualOverrides[blk.id])
                : false;
              if (cur) this.engine.clearManualOverride(blk.id);
              else this.engine.setManualOverride(blk.id, true);
              this.refresh();
            });
            items.appendChild(btn);
          }
        }
      }

      if (this.onCustomView) {
        const host = doc.createElement("div");
        host.id = "sim-custom-view";
        host.className = "sim-custom-view";
        host.style.display = "contents";
        simBodyEl.appendChild(host);
      }
    }

    refresh(snapshotArg) {
      this._syncTransportUi();
      const simEngine = this.engine;
      const el = this.elements;
      const t = this.getStrings();
      if (!simEngine) {
        if (el.simScanCountEl) el.simScanCountEl.textContent = "0";
        if (el.simTimeMsEl) el.simTimeMsEl.textContent = "0 ms";
        return;
      }
      const snap = snapshotArg || simEngine.getSnapshot();
      if (el.simScanCountEl) el.simScanCountEl.textContent = String(snap.scanCount);
      if (el.simTimeMsEl) el.simTimeMsEl.textContent = `${snap.simTimeMs} ms`;

      const simBodyEl = el.simBodyEl;
      if (simBodyEl) {
        const emptyMsg = this.doc.getElementById("sim-empty-msg");
        if (emptyMsg) emptyMsg.textContent = t.simEmpty;

        for (const node of Array.from(simBodyEl.querySelectorAll("[data-sim-i18n]"))) {
          const key = node.getAttribute("data-sim-i18n");
          if (t[key]) node.textContent = t[key];
        }

        for (const btn of Array.from(simBodyEl.querySelectorAll("[data-sim-input]"))) {
          const addr = btn.getAttribute("data-sim-input");
          const on = Boolean(snap.digital && snap.digital[addr]);
          btn.classList.toggle("on", on);
          btn.setAttribute("aria-pressed", on ? "true" : "false");
          btn.textContent = `${addr}: ${on ? "1" : "0"}`;
        }

        for (const slider of Array.from(simBodyEl.querySelectorAll("[data-sim-ai]"))) {
          const addr = slider.getAttribute("data-sim-ai");
          const val = snap.analog && snap.analog[addr] !== undefined ? snap.analog[addr] : 0;
          if (this.doc.activeElement !== slider) slider.value = String(val);
          const readout = this._analogReadouts.get(addr);
          if (readout) readout.textContent = String(val);
        }

        for (const pill of Array.from(simBodyEl.querySelectorAll("[data-sim-output]"))) {
          const addr = pill.getAttribute("data-sim-output");
          const on = Boolean(snap.digital && snap.digital[addr]);
          pill.classList.toggle("on", on);
          pill.textContent = `${addr}: ${on ? "1" : "0"}`;
        }

        for (const pill of Array.from(simBodyEl.querySelectorAll("[data-sim-analog-output]"))) {
          const addr = pill.getAttribute("data-sim-analog-output");
          const val = snap.analog && snap.analog[addr] !== undefined ? snap.analog[addr] : 0;
          pill.classList.toggle("on", val !== 0);
          pill.textContent = `${addr}: ${val}`;
        }

        for (const pill of Array.from(simBodyEl.querySelectorAll("[data-sim-block-output]"))) {
          const id = pill.getAttribute("data-sim-block-output");
          const raw = snap.blockOutputs ? snap.blockOutputs[id] : false;
          const on = isOutputEnergized(raw);
          const st = snap.blockStates && snap.blockStates[id];
          let labelVal = typeof raw === "number" ? String(raw) : (on ? "1" : "0");
          if (st && typeof st.count === "number") {
            labelVal = `${on ? "1" : "0"} (cnt=${st.count})`;
          } else if (st && typeof st.etMs === "number" && st.etMs > 0) {
            labelVal = `${on ? "1" : "0"} (${(st.etMs / 1000).toFixed(1)}s)`;
          }
          pill.classList.toggle("on", on);
          pill.textContent = `${id}: ${labelVal}`;
        }

        for (const btn of Array.from(simBodyEl.querySelectorAll("button[data-sim-override]"))) {
          const id = btn.getAttribute("data-sim-override");
          const box = btn.closest("[data-sim-override-box]");
          const hasOvr = Object.prototype.hasOwnProperty.call(snap.manualOverrides || {}, id);
          if (box) {
            box.classList.toggle("on", hasOvr);
            btn.classList.toggle("on", hasOvr);
          } else {
            const on = hasOvr && Boolean(snap.manualOverrides[id]);
            const blk = simEngine.blocks.find((b) => b.id === id);
            const op = blk ? blk.opcode : "OVR";
            btn.classList.toggle("on", on);
            btn.setAttribute("aria-pressed", on ? "true" : "false");
            btn.textContent = `${id}·${op}: ${on ? "1" : "0"}`;
          }
        }
      }

      if (this.onHighlightDiagram) this.onHighlightDiagram(snap);
      if (this.onCustomView) this.onCustomView(snap);
    }

    destroy() {
      this.stopTimer();
      const win = this.options.window || (typeof window !== "undefined" ? window : null);
      if (win && typeof win.removeEventListener === "function" && this._pageHideHandler) {
        win.removeEventListener("pagehide", this._pageHideHandler);
      }
    }
  }

  function createSimPanel(options) {
    return new SimPanel(options);
  }

  return {
    SimPanel,
    createSimPanel,
    SCAN_INTERVAL_MS,
    DEFAULT_I18N
  };
});
