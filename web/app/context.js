  "use strict";

  const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.5/full/pyodide.js";

  const LCD_TINTS = {
    default: "#dff4ce",
    white: "#f1f5f9",
    "dark-green": "#a7f3d0",
    amber: "#fde68a",
    red: "#fca5a5",
  };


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
  const simDiagramPicker = document.getElementById("sim-diagram-picker");
  const simDiagramSelect = document.getElementById("sim-diagram-select");


  let demos = [];
  let pkgHash = "dev";
  let pyodideReady = null;
  let currentExports = null; // { name, urls?: {html,json,csv,st}, html?, json?, csv?, st? }
  let currentBlobUrl = null;
  let currentProgramData = null;
  let selectedSimDiagramIndex = -1;
  let loadGeneration = 0;

  let simPanelController = null;

  const readPref = function readPref(key, fallback) {
    try {
      const val = localStorage.getItem(key);
      return val || fallback;
    } catch (e) {
      return fallback;
    }
  }
  const writePref = function writePref(key, value) {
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
      privacy: "100% Local in Your Browser (WebAssembly) — Files Never Leave Your Device",
      demos: "Demos",
      demoPlaceholder: "Instant Demos…",
      exportPlaceholder: "Export…",
      exportSt: "Export IEC ST (.st)",
      drop: "Drop a .lsc, .lld, .lma, .lnp, .mnp, or .zip archive here, or click to select",
      theme: "Toggle Theme",
      classic: "Classic",
      compact: "Compact",
      simDiagram: "Diagram",
      loadingPyodide: "Loading local WebAssembly Python engine (first drop only)…",
      parsingFile: "Inspecting locally in browser RAM…",
      errPyodideCdn: "Pyodide CDN unavailable offline. Use CLI: open-zba report <file> -o report.html",
      errFetchPkg: "Could not load demos/open_zba.zip.",
      errLocalParse: "Local parse failed",
      footer: "open-loguito / open-zba · Clean-room MIT offline inspector · Not affiliated with Siemens AG · Credentials redacted.",
    },
    es: {
      privacy: "100% Local en Navegador (WebAssembly) — Sin subir archivos",
      demos: "Demos",
      demoPlaceholder: "Demos rápidos…",
      exportPlaceholder: "Exportar…",
      exportSt: "Exportar ST IEC (.st)",
      drop: "Arrastra un archivo .lsc, .lld, .lma, .lnp, .mnp o .zip aquí, o haz clic para seleccionar",
      theme: "Cambiar Tema",
      classic: "Clásico",
      compact: "Compacto",
      simDiagram: "Diagrama",
      loadingPyodide: "Cargando motor Python WebAssembly local (solo la primera vez)…",
      parsingFile: "Inspeccionando localmente en RAM del navegador…",
      errPyodideCdn: "Pyodide CDN no disponible sin conexión. Usa la CLI: open-zba report <archivo> -o report.html",
      errFetchPkg: "No se pudo cargar demos/open_zba.zip.",
      errLocalParse: "Error de análisis local",
      footer: "open-loguito / open-zba · Inspector offline clean-room MIT · Sin afiliación con Siemens AG · Credenciales redactadas.",
    },
  };

  const setStatus = function setStatus(msg, isError) {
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


  const SIM_IFRAME_CSS = `
    g.blk-node.sim-blk-on > rect:first-of-type,
    rect.sim-lad-box-on {
      fill: var(--accent-active-bg, #DBEAFE) !important;
      stroke: var(--accent-active, #2563EB) !important;
      stroke-width: 2.4px !important;
    }
    [data-theme="dark"] g.blk-node.sim-blk-on > rect:first-of-type,
    [data-theme="dark"] rect.sim-lad-box-on {
      fill: rgba(37, 99, 235, 0.28) !important;
      stroke: #60A5FA !important;
      stroke-width: 2.4px !important;
    }
    g.blk-node.sim-blk-on > rect:nth-of-type(2),
    rect.sim-lad-hdr-on {
      stroke: var(--accent-active, #2563EB) !important;
    }
    [data-theme="dark"] g.blk-node.sim-blk-on > rect:nth-of-type(2),
    [data-theme="dark"] rect.sim-lad-hdr-on {
      stroke: #60A5FA !important;
    }
    g.blk-node.sim-blk-unsupported:not(.sim-blk-on) > rect:first-of-type {
      stroke: var(--accent-warn, #D97706) !important;
      stroke-dasharray: 4 2;
    }
    path.sim-wire-on,
    line.sim-wire-on,
    g.cut-stub.sim-wire-on line,
    line.sim-lad-on,
    path.sim-lad-on,
    rect.sim-lad-pill-on {
      stroke: var(--accent-active, #2563EB) !important;
      stroke-width: 2.5px !important;
    }
    [data-theme="dark"] path.sim-wire-on,
    [data-theme="dark"] line.sim-wire-on,
    [data-theme="dark"] g.cut-stub.sim-wire-on line,
    [data-theme="dark"] line.sim-lad-on,
    [data-theme="dark"] path.sim-lad-on,
    [data-theme="dark"] rect.sim-lad-pill-on {
      stroke: #60A5FA !important;
      stroke-width: 2.5px !important;
    }
    circle.sim-wire-on {
      fill: var(--accent-active, #2563EB) !important;
    }
    [data-theme="dark"] circle.sim-wire-on {
      fill: #60A5FA !important;
    }
    g.cut-stub.sim-wire-on text {
      fill: var(--accent-active, #2563EB) !important;
      font-weight: 700 !important;
    }
    [data-theme="dark"] g.cut-stub.sim-wire-on text {
      fill: #60A5FA !important;
      font-weight: 700 !important;
    }
    circle.sim-bubble-on {
      stroke: var(--accent-active, #2563EB) !important;
      fill: var(--accent-active-bg, #DBEAFE) !important;
      stroke-width: 2px !important;
    }
    [data-theme="dark"] circle.sim-bubble-on {
      stroke: #60A5FA !important;
      fill: rgba(37, 99, 235, 0.32) !important;
      stroke-width: 2px !important;
    }
  `;
