(function () {
  "use strict";

  const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.5/full/pyodide.js";

  const root = document.documentElement;
  const demoSel = document.getElementById("demo-select");
  const exportSel = document.getElementById("export-select");
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("file-input");
  const viewer = document.getElementById("viewer");
  const statusBanner = document.getElementById("status-banner");
  const btnTheme = document.getElementById("btn-theme");
  const btnClassic = document.getElementById("btn-layout-classic");
  const btnCompact = document.getElementById("btn-layout-compact");
  const btnEn = document.getElementById("btn-lang-en");
  const btnEs = document.getElementById("btn-lang-es");

  let demos = [];
  let pkgHash = "dev";
  let pyodideReady = null;
  let currentExports = null; // { name, urls?: {html,json,csv,st}, html?, json?, csv?, st? }
  let currentBlobUrl = null;

  function readPref(key, fallback) {
    try {
      const val = localStorage.getItem(key);
      return val || fallback;
    } catch (e) {
      return fallback;
    }
  }
  function writePref(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (e) {}
  }

  const savedTheme = readPref("open_zba_theme", "light") === "dark" ? "dark" : "light";
  const savedLang = readPref("open_zba_lang", "en") === "es" ? "es" : "en";
  const savedLayout = readPref("open_zba_layout", "classic") === "compact" ? "compact" : "classic";
  root.setAttribute("data-theme", savedTheme);
  root.setAttribute("data-layout", savedLayout);
  root.lang = savedLang;

  const I18N = {
    en: {
      privacy: "Local-only · Zero upload",
      demos: "Demos",
      demoPlaceholder: "Instant Demos…",
      exportPlaceholder: "Export…",
      exportSt: "Export IEC ST (.st)",
      drop: "Drop a .lsc, .lld, .lma, .lnp, .mnp, or .zip archive here, or click to select",
      theme: "Toggle Theme",
      classic: "Classic",
      compact: "Compact",
      loadingPyodide: "Loading local WebAssembly Python engine (first drop only)…",
      parsingFile: "Inspecting locally in browser RAM…",
      errPyodideCdn: "Pyodide CDN unavailable offline. Use CLI: open-zba report <file> -o report.html",
      errFetchPkg: "Could not load demos/open_zba.zip.",
      errLocalParse: "Local parse failed",
      footer: "open-loguito / open-zba · Clean-room MIT offline inspector · Not affiliated with Siemens AG · Credentials redacted.",
    },
    es: {
      privacy: "Solo local · Sin envíos",
      demos: "Demos",
      demoPlaceholder: "Demos rápidos…",
      exportPlaceholder: "Exportar…",
      exportSt: "Exportar ST IEC (.st)",
      drop: "Arrastra un archivo .lsc, .lld, .lma, .lnp, .mnp o .zip aquí, o haz clic para seleccionar",
      theme: "Cambiar Tema",
      classic: "Clásico",
      compact: "Compacto",
      loadingPyodide: "Cargando motor Python WebAssembly local (solo la primera vez)…",
      parsingFile: "Inspeccionando localmente en RAM del navegador…",
      errPyodideCdn: "Pyodide CDN no disponible sin conexión. Usa la CLI: open-zba report <archivo> -o report.html",
      errFetchPkg: "No se pudo cargar demos/open_zba.zip.",
      errLocalParse: "Error de análisis local",
      footer: "open-loguito / open-zba · Inspector offline clean-room MIT · Sin afiliación con Siemens AG · Credenciales redactadas.",
    },
  };

  function setStatus(msg, isError) {
    if (!statusBanner) return;
    if (!msg) {
      statusBanner.textContent = "";
      statusBanner.classList.remove("visible", "error");
      return;
    }
    statusBanner.textContent = msg;
    statusBanner.classList.add("visible");
    statusBanner.classList.toggle("error", Boolean(isError));
  }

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
      const innerControls = doc.querySelector(".header-controls");
      if (innerControls) innerControls.style.display = "none";
      const innerFooter = doc.querySelector(".footer");
      if (innerFooter) innerFooter.style.display = "none";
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

  function setViewerHtml(htmlText) {
    if (currentBlobUrl) {
      URL.revokeObjectURL(currentBlobUrl);
      currentBlobUrl = null;
    }
    viewer.style.visibility = "hidden";
    const blob = new Blob([htmlText], { type: "text/html;charset=utf-8" });
    currentBlobUrl = URL.createObjectURL(blob);
    viewer.src = currentBlobUrl;
  }

  function applyLang(lang, persist) {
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
    syncIframeState();
  }

  function applyLayout(layout, persist) {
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

  function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function loadDemo(demo) {
    if (!demo) return;
    setStatus("");
    currentExports = {
      name: demo.id,
      urls: { html: demo.html, json: demo.json, csv: demo.csv, st: demo.st },
    };
    exportSel.disabled = false;
    exportSel.value = "";
    fetch(demo.html, { cache: "no-store" })
      .then((res) => res.text())
      .then((htmlText) => setViewerHtml(htmlText))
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
    if (!currentExports || !kind) return;
    const base = currentExports.name || "open_zba";
    if (currentExports.urls && currentExports.urls[kind]) {
      const url = currentExports.urls[kind];
      const a = document.createElement("a");
      a.href = url;
      a.download = url.split("/").pop() || `${base}.${kind}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      return;
    }
    if (kind === "html" && currentExports.html) {
      downloadBlob(new Blob([currentExports.html], { type: "text/html;charset=utf-8" }), `${base}_dossier.html`);
    } else if (kind === "json" && currentExports.json) {
      downloadBlob(new Blob([currentExports.json], { type: "application/json;charset=utf-8" }), `${base}.json`);
    } else if (kind === "csv" && currentExports.csv) {
      downloadBlob(new Blob([currentExports.csv], { type: "text/csv;charset=utf-8" }), `${base}_hardware.csv`);
    } else if (kind === "st" && currentExports.st) {
      downloadBlob(new Blob([currentExports.st], { type: "text/plain;charset=utf-8" }), `${base}.st`);
    }
  });

  async function ensurePyodide() {
    if (pyodideReady) return pyodideReady;
    const t = I18N[root.lang] || I18N.en;
    setStatus(t.loadingPyodide, false);
    pyodideReady = (async () => {
      try {
        await new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = PYODIDE_URL;
          s.onload = resolve;
          s.onerror = () => reject(new Error(t.errPyodideCdn));
          document.head.appendChild(s);
        });
        const py = await window.loadPyodide();
        const pkgResp = await fetch(`demos/open_zba.zip?v=${encodeURIComponent(pkgHash)}`, {
          cache: "no-store",
        });
        if (!pkgResp.ok) throw new Error(t.errFetchPkg);
        const pkgBuf = new Uint8Array(await pkgResp.arrayBuffer());
        py.FS.writeFile("/open_zba.zip", pkgBuf);
        await py.runPythonAsync(`
import sys, zipfile
with zipfile.ZipFile("/open_zba.zip", "r") as zf:
    zf.extractall("/pkg")
if "/pkg" not in sys.path:
    sys.path.insert(0, "/pkg")
`);
        return py;
      } catch (err) {
        pyodideReady = null;
        throw err;
      }
    })();
    return pyodideReady;
  }

  async function handleFile(file) {
    if (!file) return;
    const t = I18N[root.lang] || I18N.en;
    let py = null;
    let inPath = null;
    try {
      py = await ensurePyodide();
      setStatus(t.parsingFile, false);
      const buf = new Uint8Array(await file.arrayBuffer());
      const safeName = file.name.replace(/[^A-Za-z0-9_.-]+/g, "_");
      inPath = "/input/" + safeName;
      py.FS.mkdirTree("/input");
      py.FS.writeFile(inPath, buf);
      py.globals.set("INPUT_PATH", inPath);
      py.globals.set("DISPLAY_NAME", file.name);

      const resJson = await py.runPythonAsync(`
import json
from pathlib import Path
from open_zba.cli import inspect_bytes
from open_zba.fbd_to_st import export_project_st
from open_zba.render_html import build_hardware_csv, render_html_dossier

_raw = Path(INPUT_PATH).read_bytes()
_dossier = inspect_bytes(_raw, path=DISPLAY_NAME)
json.dumps({
    "name": Path(DISPLAY_NAME).stem or "open_zba",
    "html": render_html_dossier(_dossier),
    "json": json.dumps(_dossier.to_dict(), indent=2),
    "csv": build_hardware_csv(_dossier),
    "st": export_project_st(_dossier),
})
`);
      const res = JSON.parse(resJson);
      currentExports = {
        name: res.name,
        html: res.html,
        json: res.json,
        csv: res.csv,
        st: res.st,
      };
      demoSel.value = "";
      exportSel.disabled = false;
      exportSel.value = "";
      setStatus("");
      setViewerHtml(res.html);
    } catch (err) {
      const detail = err && err.message ? err.message : String(err);
      setStatus(`${t.errLocalParse}: ${detail}`, true);
    } finally {
      if (py && inPath) {
        try { py.FS.unlink(inPath); } catch (_) {}
      }
    }
  }

  fileInput.addEventListener("change", () => {
    handleFile(fileInput.files && fileInput.files[0]);
    fileInput.value = "";
  });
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
      pkgHash = manifest.pkg_hash || "dev";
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
