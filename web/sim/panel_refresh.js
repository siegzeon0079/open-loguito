(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./panel_base.js"));
  } else {
    root.PlcSimPanelRefresh = factory(root.PlcSimPanelBase);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (base) {
  "use strict";
  const { isOutputEnergized } = base;
  return {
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
            } else if (st) {
              const metrics = Object.entries(st)
                .filter(([key, value]) => typeof value === "number" && key !== "etMs" && /(?:ms|count|freq|pulses)$/i.test(key))
                .map(([key, value]) => `${key}=${value}`);
              if (metrics.length) labelVal = `${on ? "1" : "0"} (${metrics.join(", ")})`;
              else if (typeof st.etMs === "number" && st.etMs > 0) {
                labelVal = `${on ? "1" : "0"} (${(st.etMs / 1000).toFixed(1)}s)`;
              }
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
      },
      destroy() {
        this.stopTimer();
        const win = this.options.window || (typeof window !== "undefined" ? window : null);
        if (win && typeof win.removeEventListener === "function" && this._pageHideHandler) {
          win.removeEventListener("pagehide", this._pageHideHandler);
        }
      },
  };
});
