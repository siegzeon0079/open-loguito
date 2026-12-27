(function () {
  const root = document.documentElement;
  const demoSel = document.getElementById("demo-select");
  const exportSel = document.getElementById("export-select");
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("file-input");
  const viewer = document.getElementById("viewer");
  const btnTheme = document.getElementById("btn-theme");
  const btnClassic = document.getElementById("btn-layout-classic");
  const btnCompact = document.getElementById("btn-layout-compact");
  const btnEn = document.getElementById("btn-lang-en");
  const btnEs = document.getElementById("btn-lang-es");

  let demos = [];
  let activeDemo = null;
  let currentBlobUrl = null;

  const I18N = {
    en: {
      privacy: "Local-only · Zero upload",
      demos: "Demos",
      demoPlaceholder: "Instant Demos…",
      exportPlaceholder: "Export…",
      drop: "Drop a .lsc, .lld, .lma, .lnp, .mnp, or .zip archive here, or click to select",
      theme: "Toggle Theme",
      classic: "Classic",
      compact: "Compact",
      footer: "open-loguito / open-zba · Clean-room MIT offline inspector · Not affiliated with Siemens AG · Credentials redacted.",
    },
    es: {
      privacy: "Solo local · Sin envíos",
      demos: "Demos",
      demoPlaceholder: "Demos rápidos…",
      exportPlaceholder: "Exportar…",
      drop: "Arrastra un archivo .lsc, .lld, .lma, .lnp, .mnp o .zip aquí, o haz clic para seleccionar",
      theme: "Cambiar Tema",
      classic: "Clásico",
      compact: "Compacto",
      footer: "open-loguito / open-zba · Inspector offline clean-room MIT · Sin afiliación con Siemens AG · Credenciales redactadas.",
    },
  };

  function syncIframeState() {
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
      // Hide redundant inner controls & footer when embedded in outer shell
      const innerControls = doc.querySelector(".header-controls");
      if (innerControls) innerControls.style.display = "none";
      const innerFooter = doc.querySelector(".footer");
      if (innerFooter) innerFooter.style.display = "none";
      // Sync inner layout/lang active button classes and trigger inner i18n
      const layoutBtn = doc.querySelector(`[data-set-layout="${layout}"]`);
      if (layoutBtn) layoutBtn.click();
      const langBtn = doc.querySelector(`[data-set-lang="${lang}"]`);
      if (langBtn) langBtn.click();
      viewer.style.visibility = "visible";
    } catch (_) {
      viewer.style.visibility = "visible";
    }
  }

  viewer.addEventListener("load", syncIframeState);

  function applyLang(lang) {
    root.lang = lang;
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
    syncIframeState();
  }

  function applyLayout(layout) {
    root.setAttribute("data-layout", layout);
    btnClassic.classList.toggle("active", layout === "classic");
    btnCompact.classList.toggle("active", layout === "compact");
    syncIframeState();
  }

  btnTheme.addEventListener("click", () => {
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    syncIframeState();
  });
  btnClassic.addEventListener("click", () => applyLayout("classic"));
  btnCompact.addEventListener("click", () => applyLayout("compact"));
  btnEn.addEventListener("click", () => applyLang("en"));
  btnEs.addEventListener("click", () => applyLang("es"));

  function loadDemo(demo) {
    if (!demo) return;
    activeDemo = demo;
    exportSel.disabled = false;
    if (currentBlobUrl) {
      URL.revokeObjectURL(currentBlobUrl);
      currentBlobUrl = null;
    }
    viewer.style.visibility = "hidden";
    fetch(demo.html, { cache: "no-store" })
      .then((res) => res.text())
      .then((htmlText) => {
        const blob = new Blob([htmlText], { type: "text/html;charset=utf-8" });
        currentBlobUrl = URL.createObjectURL(blob);
        viewer.src = currentBlobUrl;
      })
      .catch(() => {
        viewer.src = demo.html;
      });
  }

  demoSel.addEventListener("change", () => {
    const found = demos.find((d) => d.id === demoSel.value);
    if (found) loadDemo(found);
  });

  exportSel.addEventListener("change", () => {
    const kind = exportSel.value;
    exportSel.value = "";
    if (!activeDemo || !kind) return;
    const url = activeDemo[kind];
    if (!url) return;
    const a = document.createElement("a");
    a.href = url;
    a.download = url.split("/").pop() || `export.${kind}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  });

  // Dropzone local metadata note (offline pure-static shell; CLI provides full parsing)
  function handleFile(file) {
    if (!file) return;
    demoSel.value = "";
    const msg =
      root.lang === "es"
        ? `Archivo seleccionado: ${file.name} (${file.size} bytes). Usa \`open-zba report "${file.name}" -o report.html\` para inspección completa offline.`
        : `Selected file: ${file.name} (${file.size} bytes). Run \`open-zba report "${file.name}" -o report.html\` for full offline inspection.`;
    const safeHtml =
      `<!DOCTYPE html><html lang="${root.lang}" data-theme="${root.getAttribute("data-theme")}">` +
      `<body style="font-family:Segoe UI,system-ui,sans-serif;padding:24px;background:var(--bg-canvas,#ECEEF2);color:#1E242B;">` +
      `<h2>open-loguito</h2><p>${msg.replace(/</g, "&lt;")}</p></body></html>`;
    if (currentBlobUrl) URL.revokeObjectURL(currentBlobUrl);
    currentBlobUrl = URL.createObjectURL(new Blob([safeHtml], { type: "text/html" }));
    viewer.src = currentBlobUrl;
  }

  fileInput.addEventListener("change", () => handleFile(fileInput.files && fileInput.files[0]));
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  });

  fetch("demos/manifest.json", { cache: "no-store" })
    .then((r) => r.json())
    .then((manifest) => {
      demos = Array.isArray(manifest.demos) ? manifest.demos : [];
      for (const d of demos) {
        const opt = document.createElement("option");
        opt.value = d.id;
        opt.textContent = d.label;
        demoSel.appendChild(opt);
      }
      if (demos.length > 0) {
        demoSel.value = demos[0].id;
        loadDemo(demos[0]);
      }
    })
    .catch((err) => {
      console.error("Failed to load demo manifest:", err);
    });
})();
