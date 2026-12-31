"use strict";
  const isOutputEnergized = function isOutputEnergized(val) {
    if (typeof val === "number") return Number.isFinite(val) && val !== 0;
    return Boolean(val);
  }

  const SIM_HIGHLIGHT_CLASSES = [
    "sim-blk-on",
    "sim-blk-unsupported",
    "sim-wire-on",
    "sim-bubble-on",
    "sim-lad-on",
    "sim-lad-box-on",
    "sim-lad-hdr-on",
    "sim-lad-pill-on",
  ];

  const clearSimHighlightClasses = function clearSimHighlightClasses(doc) {
    if (!doc || !doc.body) return;
    for (const cls of SIM_HIGHLIGHT_CLASSES) {
      for (const el of Array.from(doc.querySelectorAll("." + cls))) {
        el.classList.remove(cls);
      }
    }
  }

  const clearIframeSimVisuals = function clearIframeSimVisuals() {
    let doc = null;
    try {
      doc = viewer && viewer.contentDocument;
    } catch (_) {
      return;
    }
    if (!doc || !doc.body) return;
    clearSimHighlightClasses(doc);

    // Restore static dossier LCD preview cards if modified
    for (const card of Array.from(doc.querySelectorAll(".hmi-bezel-card"))) {
      const wrap = card.querySelector(".hmi-lcd-wrap");
      if (wrap) {
        const origTint = wrap.getAttribute("data-orig-tint");
        if (origTint) wrap.style.setProperty("--hmi-tint", origTint);
      }
      const bm = card.querySelector("[data-hmi-bm]");
      const tde = card.querySelector("[data-hmi-tde]");
      if (bm && bm.hasAttribute("data-orig-html")) bm.innerHTML = bm.getAttribute("data-orig-html");
      if (tde && tde.hasAttribute("data-orig-html")) tde.innerHTML = tde.getAttribute("data-orig-html");

      const blkPill = card.querySelector('[data-hmi-field="block"]');
      if (blkPill && blkPill.hasAttribute("data-orig-text")) {
        blkPill.textContent = blkPill.getAttribute("data-orig-text");
      }
      const prioPill = card.querySelector('[data-hmi-field="priority"]');
      if (prioPill && prioPill.hasAttribute("data-orig-text")) {
        prioPill.textContent = prioPill.getAttribute("data-orig-text");
      }
      const select = card.querySelector(".hmi-screen");
      if (select && select.hasAttribute("data-orig-value")) {
        select.value = select.getAttribute("data-orig-value");
      }
      for (const btn of Array.from(card.querySelectorAll(".hmi-light-btn"))) {
        if (btn.hasAttribute("data-orig-active")) {
          btn.classList.toggle("hmi-active", btn.getAttribute("data-orig-active") === "1");
        }
      }
    }
  }

  const renderLcdRowsHtml = function renderLcdRowsHtml(rows, cols, lines) {
    const out = [];
    for (let r = 0; r < rows; r++) {
      const raw = lines && lines[r] !== undefined ? String(lines[r]) : "";
      const padded = raw.slice(0, cols).padEnd(cols, " ");
      const escaped = padded
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
      out.push(`<div class="hmi-lcd-row">${escaped}</div>`);
    }
    return out.join("");
  }

  const getSimStrings = function getSimStrings() {
    if (simPanelController && typeof simPanelController.getStrings === "function") {
      return simPanelController.getStrings(root.lang);
    }
    const defaults = (window.SimPanel && window.SimPanel.DEFAULT_I18N) || {};
    return defaults[root.lang] || defaults.en || { simIdleLcd: "RUN · NO ACTIVE MSG", simLcd: "LOGO! LCD Preview" };
  }
