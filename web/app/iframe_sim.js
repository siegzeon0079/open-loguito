"use strict";
  const syncIframeLcd = function syncIframeLcd(doc, snap) {
    if (!doc || !snap || !snap.lcd) return;
    const t = getSimStrings();
    const lcd = snap.lcd;
    const tint = LCD_TINTS[lcd.backlight] || LCD_TINTS.default;
    const displayLines = lcd.active && lcd.lines.length > 0 ? lcd.lines : [t.simIdleLcd];

    for (const card of Array.from(doc.querySelectorAll(".hmi-bezel-card"))) {
      const wrap = card.querySelector(".hmi-lcd-wrap");
      if (!wrap) continue;
      if (!wrap.hasAttribute("data-orig-tint")) {
        wrap.setAttribute("data-orig-tint", wrap.style.getPropertyValue("--hmi-tint") || LCD_TINTS.default);
      }
      wrap.style.setProperty("--hmi-tint", tint);

      const bmCols = Number(wrap.getAttribute("data-hmi-bm-cols")) || 16;
      const bmRows = Number(wrap.getAttribute("data-hmi-bm-rows")) || 6;
      const tdeCols = Number(wrap.getAttribute("data-hmi-tde-cols")) || 20;
      const tdeRows = Number(wrap.getAttribute("data-hmi-tde-rows")) || 6;

      const bm = card.querySelector("[data-hmi-bm]");
      const tde = card.querySelector("[data-hmi-tde]");
      if (bm) {
        if (!bm.hasAttribute("data-orig-html")) bm.setAttribute("data-orig-html", bm.innerHTML);
        bm.innerHTML = renderLcdRowsHtml(bmRows, bmCols, displayLines);
      }
      if (tde) {
        if (!tde.hasAttribute("data-orig-html")) tde.setAttribute("data-orig-html", tde.innerHTML);
        tde.innerHTML = renderLcdRowsHtml(tdeRows, tdeCols, displayLines);
      }

      const blkPill = card.querySelector('[data-hmi-field="block"]');
      if (blkPill) {
        if (!blkPill.hasAttribute("data-orig-text")) {
          blkPill.setAttribute("data-orig-text", blkPill.textContent || "");
        }
        if (lcd.blockId) blkPill.textContent = "Block ID " + lcd.blockId;
      }
      const prioPill = card.querySelector('[data-hmi-field="priority"]');
      if (prioPill) {
        if (!prioPill.hasAttribute("data-orig-text")) {
          prioPill.setAttribute("data-orig-text", prioPill.textContent || "");
        }
        prioPill.textContent = "Priority " + (lcd.priority !== null && lcd.priority !== undefined ? lcd.priority : "-");
      }

      const select = card.querySelector(".hmi-screen");
      if (select) {
        if (!select.hasAttribute("data-orig-value")) {
          select.setAttribute("data-orig-value", select.value);
        }
        if (lcd.blockId && Array.isArray(lcd.messages)) {
          const idx = lcd.messages.findIndex((m) => m.blockId === lcd.blockId);
          if (idx >= 0) select.value = String(idx);
        }
      }

      for (const btn of Array.from(card.querySelectorAll(".hmi-light-btn"))) {
        if (!btn.hasAttribute("data-orig-active")) {
          btn.setAttribute("data-orig-active", btn.classList.contains("hmi-active") ? "1" : "0");
        }
        btn.classList.toggle("hmi-active", btn.getAttribute("data-hmi-tint") === tint);
      }
    }
  }

  const applySimSnapshotToIframe = function applySimSnapshotToIframe(snap) {
    if (!snap) return;
    const doc = ensureIframeSimBindings();
    if (!doc || !doc.body) return;

    const outputs = snap.blockOutputs || {};
    const unsupportedSet = new Set(snap.unsupportedBlocks || []);

    clearSimHighlightClasses(doc);
    const activeCards = selectedSimDiagramIndex >= 0
      ? Array.from(doc.querySelectorAll(`[data-sim-diagram-index="${selectedSimDiagramIndex}"]`))
      : [];
    const allEntries = getSimulatableDiagramEntries(currentProgramData);
    const scopes = activeCards.length > 0 ? activeCards : (allEntries.length <= 1 ? [doc] : []);
    const queryScoped = (selector) => {
      const found = [];
      for (const scope of scopes) {
        if (scope === doc) found.push(...Array.from(doc.querySelectorAll(selector)));
        else found.push(...Array.from(scope.querySelectorAll(selector)));
      }
      return found;
    };

    // Incoming energized state per target block for LAD rung bus highlight
    const targetInputEnergized = {};
    for (const ws of snap.wireStates || []) {
      if (ws.energized) targetInputEnergized[ws.target_block] = true;
    }

    for (const el of queryScoped("[data-sim-block]")) {
      const id = el.getAttribute("data-sim-block");
      const on = isOutputEnergized(outputs[id]);
      el.classList.toggle("sim-blk-on", on);
      el.classList.toggle("sim-blk-unsupported", unsupportedSet.has(id));
    }

    for (const el of queryScoped("[data-sim-wire-src]")) {
      const srcId = el.getAttribute("data-sim-wire-src");
      const on = Object.prototype.hasOwnProperty.call(outputs, srcId)
        ? isOutputEnergized(outputs[srcId])
        : Boolean(snap.digital && snap.digital[srcId]);
      el.classList.toggle("sim-wire-on", on);
    }

    for (const el of queryScoped("[data-sim-bubble-src]")) {
      const srcId = el.getAttribute("data-sim-bubble-src");
      const srcOn = Object.prototype.hasOwnProperty.call(outputs, srcId)
        ? isOutputEnergized(outputs[srcId])
        : Boolean(snap.digital && snap.digital[srcId]);
      el.classList.toggle("sim-bubble-on", !srcOn);
    }

    for (const el of queryScoped("[data-sim-lad-contact]")) {
      const id = el.getAttribute("data-sim-lad-contact");
      const isNeg = el.getAttribute("data-sim-lad-neg") === "1";
      const rawOn = Object.prototype.hasOwnProperty.call(outputs, id)
        ? isOutputEnergized(outputs[id])
        : Boolean(snap.digital && snap.digital[id]);
      const cond = isNeg ? !rawOn : rawOn;
      if (el.tagName.toLowerCase() === "rect") el.classList.toggle("sim-lad-pill-on", cond);
      else el.classList.toggle("sim-lad-on", cond);
    }

    for (const el of queryScoped("[data-sim-lad-box]")) {
      const id = el.getAttribute("data-sim-lad-box");
      el.classList.toggle("sim-lad-box-on", isOutputEnergized(outputs[id]));
    }
    for (const el of queryScoped("[data-sim-lad-hdr]")) {
      const id = el.getAttribute("data-sim-lad-hdr");
      el.classList.toggle("sim-lad-hdr-on", isOutputEnergized(outputs[id]));
    }
    for (const el of queryScoped("[data-sim-lad-pill]")) {
      const id = el.getAttribute("data-sim-lad-pill");
      el.classList.toggle("sim-lad-pill-on", isOutputEnergized(outputs[id]));
    }
    for (const el of queryScoped("[data-sim-lad-coil]")) {
      const id = el.getAttribute("data-sim-lad-coil");
      const on = isOutputEnergized(outputs[id]) || Boolean(snap.digital && snap.digital[id]);
      el.classList.toggle("sim-lad-on", on);
    }
    for (const el of queryScoped("[data-sim-lad-rung]")) {
      const id = el.getAttribute("data-sim-lad-rung");
      const on = Boolean(targetInputEnergized[id]) || isOutputEnergized(outputs[id]);
      el.classList.toggle("sim-lad-on", on);
    }
  }
