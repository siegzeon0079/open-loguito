"use strict";
  const syncIframeState = function syncIframeState() {
    try {
      const doc = viewer.contentDocument;
      if (!doc || !doc.documentElement) return;
      const theme = root.getAttribute("data-theme") || "light";
      const layout = root.getAttribute("data-layout") || "classic";
      const lang = root.lang || "en";
      doc.documentElement.setAttribute("data-embedded", "true");
      doc.documentElement.setAttribute("data-theme", theme);
      doc.documentElement.setAttribute("data-layout", layout);
      doc.documentElement.setAttribute("lang", lang);
      const innerControls = doc.querySelector(".header-controls");
      if (innerControls) innerControls.style.display = "none";
      const innerFooter = doc.querySelector(".footer");
      if (innerFooter) innerFooter.style.display = "none";
      const layoutBtn = doc.querySelector(`[data-set-layout="${layout}"]`);
      if (layoutBtn) layoutBtn.click();
      const langBtn = doc.querySelector(`[data-set-lang="${lang}"]`);
      if (langBtn) langBtn.click();
      bindIframeDiagramClicks(doc);
      ensureIframeSimBindings();
      viewer.style.visibility = "visible";
      if (simPanelController && simPanelController.isActive() && simPanelController.getEngine()) {
        simPanelController.refresh();
      }
    } catch (_) {
      viewer.style.visibility = "visible";
    }
  }

  viewer.addEventListener("load", syncIframeState);

  const setViewerHtml = function setViewerHtml(htmlText) {
    if (currentBlobUrl) {
      URL.revokeObjectURL(currentBlobUrl);
      currentBlobUrl = null;
    }
    viewer.style.visibility = "hidden";
    const blob = new Blob([htmlText], { type: "text/html;charset=utf-8" });
    currentBlobUrl = URL.createObjectURL(blob);
    viewer.src = currentBlobUrl;
  }

  const applyLang = function applyLang(lang, persist) {
    root.lang = lang;
    if (persist !== false) writePref("open_zba_lang", lang);
    btnEn.classList.toggle("active", lang === "en");
    btnEs.classList.toggle("active", lang === "es");
    const t = I18N[lang] || I18N.en;
    document.getElementById("privacy-pill").textContent = t.privacy;
    document.getElementById("lbl-demos").textContent = t.demos;
    document.getElementById("dropzone-text").textContent = t.drop;
    btnTheme.textContent = t.theme;
    btnClassic.textContent = t.classic;
    btnCompact.textContent = t.compact;
    document.getElementById("footer-disclaimer").textContent = t.footer;
    if (demoSel.options.length > 0) demoSel.options[0].textContent = t.demoPlaceholder;
    if (exportSel.options.length > 0) exportSel.options[0].textContent = t.exportPlaceholder;
    const exportStOpt = document.getElementById("export-option-st");
    if (exportStOpt) exportStOpt.textContent = t.exportSt;
    const simDiagLabel = document.getElementById("lbl-sim-diagram");
    if (simDiagLabel) simDiagLabel.textContent = t.simDiagram;
    if (simDiagramSelect) simDiagramSelect.setAttribute("aria-label", t.simDiagram);
    if (simPanelController) simPanelController.setLang(lang);
    syncIframeState();
  }

  const applyLayout = function applyLayout(layout, persist) {
    root.setAttribute("data-layout", layout);
    if (persist !== false) writePref("open_zba_layout", layout);
    btnClassic.classList.toggle("active", layout === "classic");
    btnCompact.classList.toggle("active", layout === "compact");
    syncIframeState();
  }

  btnTheme.addEventListener("click", () => {
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    writePref("open_zba_theme", next);
    syncIframeState();
  });
  btnClassic.addEventListener("click", () => applyLayout("classic"));
  btnCompact.addEventListener("click", () => applyLayout("compact"));
  btnEn.addEventListener("click", () => applyLang("en"));
  btnEs.addEventListener("click", () => applyLang("es"));

  // Apply persisted preferences immediately before rendering first demo
  applyLang(savedLang, false);
  applyLayout(savedLayout, false);
