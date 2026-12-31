(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./panel_base.js"));
  } else {
    root.PlcSimPanelTransport = factory(root.PlcSimPanelBase);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (base) {
  "use strict";
  const { DEFAULT_I18N } = base;
  return {
      getStrings(lang) {
        const code = lang || this.lang || (this.root && this.root.lang) || "en";
        const base = DEFAULT_I18N[code] || DEFAULT_I18N.en;
        const override = this.i18nOverrides[code] || {};
        return Object.assign({}, base, override);
      },
      setLang(lang) {
        this.lang = lang || "en";
        this._syncTransportUi();
        if (this.active) this.refresh();
        return this;
      },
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
      },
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
      },
      stopTimer() {
        if (this.intervalId !== null) {
          clearInterval(this.intervalId);
          this.intervalId = null;
        }
        this.running = false;
        this._syncTransportUi();
        return this;
      },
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
      },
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
      },
      isActive() {
        return this.active;
      },
      getEngine() {
        return this.engine;
      },
      getSnapshot(snapshotArg) {
        if (snapshotArg) return snapshotArg;
        return this.engine ? this.engine.getSnapshot() : null;
      },
  };
});
