(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module && module.exports) {
    module.exports = factory(require("./panel_base.js"));
  } else {
    root.PlcSimPanelControls = factory(root.PlcSimPanelBase);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (base) {
  "use strict";
  const { asPanelNumber } = base;
  return {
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
      },
  };
});
