(function () {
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
      simDiagram: "Diagram",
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
      simDiagram: "Diagrama",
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

  function buildDiagramIdMaps(programData) {
    const diagrams = programData && Array.isArray(programData.diagrams) ? programData.diagrams : [];
    return diagrams.map((diagram, index) => {
      const idMap = new Map();
      const usedIds = new Set();
      const blocks = Array.isArray(diagram && diagram.blocks) ? diagram.blocks : [];
      blocks.forEach((raw, idx) => {
        if (!raw || typeof raw !== "object") return;
        const rawId = raw.id !== undefined && raw.id !== null && raw.id !== ""
          ? String(raw.id)
          : "B" + String(idx + 1).padStart(3, "0");
        let id = rawId;
        if (usedIds.has(id.toLowerCase())) {
          let suffix = 2;
          while (usedIds.has((rawId + "_" + suffix).toLowerCase())) suffix++;
          id = rawId + "_" + suffix;
        }
        usedIds.add(id.toLowerCase());
        idMap.set(rawId.toLowerCase(), id);
      });
      return { diagram, index, idMap };
    });
  }

  function getSimulatableDiagramEntries(programData) {
    const diagrams = programData && Array.isArray(programData.diagrams) ? programData.diagrams : [];
    const entries = [];
    const seenLabels = new Map();
    diagrams.forEach((diagram, index) => {
      if (!diagram || typeof diagram !== "object") return;
      const kind = String(diagram.kind || "").toLowerCase();
      if (kind === "udf") return;
      const fallback = kind === "kop" ? `kop_${index + 1}` : `fbd_${index + 1}`;
      let label = diagram.name ? String(diagram.name) : fallback;
      const labelKey = label.toLowerCase();
      const count = (seenLabels.get(labelKey) || 0) + 1;
      seenLabels.set(labelKey, count);
      if (count > 1) label = `${label} (${count})`;
      entries.push({ diagram, index, label });
    });
    return entries;
  }

  function updateSimDiagramSelector() {
    if (!simDiagramPicker || !simDiagramSelect) return;
    const entries = getSimulatableDiagramEntries(currentProgramData);
    const show = entries.length > 1;
    simDiagramPicker.hidden = !show;
    if (!show) {
      simDiagramSelect.innerHTML = "";
      return;
    }
    if (!entries.some((entry) => entry.index === selectedSimDiagramIndex)) {
      selectedSimDiagramIndex = entries[0].index;
    }
    simDiagramSelect.innerHTML = "";
    for (const entry of entries) {
      const opt = document.createElement("option");
      opt.value = String(entry.index);
      opt.textContent = entry.label;
      if (entry.index === selectedSimDiagramIndex) opt.selected = true;
      simDiagramSelect.appendChild(opt);
    }
    simDiagramSelect.value = String(selectedSimDiagramIndex);
  }

  function resetSimDiagramSelection() {
    const entries = getSimulatableDiagramEntries(currentProgramData);
    selectedSimDiagramIndex = entries.length > 0 ? entries[0].index : -1;
    updateSimDiagramSelector();
  }

  function buildScopedProgramData() {
    const base = currentProgramData || { diagrams: [] };
    const entries = getSimulatableDiagramEntries(currentProgramData);
    if (entries.length === 0) return base;
    let selected = entries.find((entry) => entry.index === selectedSimDiagramIndex);
    if (!selected) {
      selected = entries[0];
      selectedSimDiagramIndex = selected.index;
    }
    return Object.assign({}, base, { diagrams: [selected.diagram] });
  }

  function selectSimDiagramByIndex(index) {
    const entries = getSimulatableDiagramEntries(currentProgramData);
    if (!entries.some((entry) => entry.index === index)) return false;
    if (selectedSimDiagramIndex === index) {
      updateSimDiagramSelector();
      return true;
    }
    selectedSimDiagramIndex = index;
    updateSimDiagramSelector();
    clearIframeSimVisuals();
    if (simPanelController && simPanelController.isActive()) {
      simPanelController.activate();
    }
    return true;
  }

  function bindFbdSvg(svg, diagram, idMap) {
    if (!svg || svg.getAttribute("data-sim-svg-bound") === "1") return;
    svg.setAttribute("data-sim-svg-bound", "1");
    if (svg.classList.contains("fbd-nets-svg")) return;

    const blkNodes = Array.from(svg.querySelectorAll(":scope > g.blk-node"));
    if (blkNodes.length === 0) return;

    const uniqueBlocks = [];
    const seenIds = new Set();
    for (const blk of Array.isArray(diagram.blocks) ? diagram.blocks : []) {
      if (!blk || seenIds.has(blk.id)) continue;
      seenIds.add(blk.id);
      uniqueBlocks.push(blk);
    }

    const boundCount = Math.min(blkNodes.length, uniqueBlocks.length);
    for (let i = 0; i < boundCount; i++) {
      const rawId = String(uniqueBlocks[i].id);
      const simId = idMap.get(rawId.toLowerCase()) || rawId;
      blkNodes[i].setAttribute("data-sim-block", simId);
    }

    // Bind FBD wires in exact deterministic emission order matching render_svg.py
    const posSet = new Set(uniqueBlocks.slice(0, boundCount).map((b) => b.id));
    const seenWires = new Set();
    const activeWires = [];
    const outCountBySource = new Map();
    for (const conn of Array.isArray(diagram.connections) ? diagram.connections : []) {
      if (!conn || conn.source_block === conn.target_block) continue;
      if (!posSet.has(conn.source_block) || !posSet.has(conn.target_block)) continue;
      const wkey = `${conn.source_block}\0${conn.target_block}\0${conn.target_pin || ""}\0${Boolean(conn.negate)}`;
      if (seenWires.has(wkey)) continue;
      seenWires.add(wkey);
      activeWires.push(conn);
      if (!conn.is_cut) {
        outCountBySource.set(conn.source_block, (outCountBySource.get(conn.source_block) || 0) + 1);
      }
    }

    const wireEls = [];
    let pastHeader = false;
    for (const child of Array.from(svg.children)) {
      const tag = child.tagName.toLowerCase();
      if (child.classList.contains("svg-hdr")) {
        pastHeader = true;
        continue;
      }
      if (!pastHeader) continue;
      if (child.classList.contains("blk-node")) break;
      if (tag === "path" || tag === "line" || tag === "circle" || child.classList.contains("cut-stub")) {
        wireEls.push(child);
      }
    }

    let cursor = 0;
    const take = (expectedTagOrClass) => {
      while (cursor < wireEls.length) {
        const el = wireEls[cursor++];
        const tag = el.tagName.toLowerCase();
        if (tag === expectedTagOrClass || el.classList.contains(expectedTagOrClass)) return el;
      }
      return null;
    };

    const drawnTrunks = new Set();
    const drawnCutSrc = new Set();
    for (const conn of activeWires) {
      const srcSim = idMap.get(String(conn.source_block).toLowerCase()) || String(conn.source_block);
      const dstSim = idMap.get(String(conn.target_block).toLowerCase()) || String(conn.target_block);
      if (conn.is_cut) {
        const stubKey = `${conn.source_block}->${conn.target_block}`;
        if (!drawnCutSrc.has(stubKey)) {
          drawnCutSrc.add(stubKey);
          const sStub = take("cut-stub");
          if (sStub) sStub.setAttribute("data-sim-wire-src", srcSim);
        }
        const tStub = take("cut-stub");
        if (tStub) tStub.setAttribute("data-sim-wire-src", srcSim);
        if (conn.negate) {
          const bub = take("circle");
          if (bub) bub.setAttribute("data-sim-bubble-src", srcSim);
        }
        continue;
      }

      const isFanout = (outCountBySource.get(conn.source_block) || 0) >= 2;
      if (isFanout && !drawnTrunks.has(conn.source_block)) {
        drawnTrunks.add(conn.source_block);
        const trunkLine = take("line");
        if (trunkLine) trunkLine.setAttribute("data-sim-wire-src", srcSim);
        const juncDot = take("circle");
        if (juncDot) juncDot.setAttribute("data-sim-wire-src", srcSim);
      }
      const pathEl = take("path");
      if (pathEl) {
        pathEl.setAttribute("data-sim-wire-src", srcSim);
        pathEl.setAttribute("data-sim-wire-dst", dstSim);
      }
      if (conn.negate) {
        const bub = take("circle");
        if (bub) bub.setAttribute("data-sim-bubble-src", srcSim);
      }
    }
  }

  function resolveSimIdFromToken(token, diagram, idMap) {
    if (!token) return "";
    const low = String(token).trim().toLowerCase();
    if (idMap.has(low)) return idMap.get(low);
    const blocks = Array.isArray(diagram.blocks) ? diagram.blocks : [];
    const byName = blocks.find((b) => b && b.name && String(b.name).trim().toLowerCase() === low);
    if (byName) return idMap.get(String(byName.id).toLowerCase()) || String(byName.id);
    return String(token).trim();
  }

  function bindLadSvg(svg, diagram, idMap) {
    if (!svg || svg.getAttribute("data-sim-svg-bound") === "1") return;
    svg.setAttribute("data-sim-svg-bound", "1");

    // 1. Bind contacts via <text><title>BLOCK_ID ...</title></text>
    const titles = Array.from(svg.querySelectorAll("text > title"));
    for (const titleEl of titles) {
      const textEl = titleEl.parentElement;
      if (!textEl) continue;
      const rawTitle = (titleEl.textContent || "").trim();
      const firstTok = rawTitle.split(/\s+/)[0];
      const simId = resolveSimIdFromToken(firstTok, diagram, idMap);
      if (!simId) continue;

      const symEls = [];
      let isNc = false;
      let cur = textEl.previousElementSibling;
      let steps = 0;
      while (cur && steps < 7) {
        const tag = cur.tagName.toLowerCase();
        if (tag === "text" || tag === "g" || tag === "path") break;
        if (tag === "line") {
          const sw = parseFloat(cur.getAttribute("stroke-width") || "0");
          if (sw >= 2.4) break; // Power rail
          const x1 = parseFloat(cur.getAttribute("x1") || "0");
          const y1 = parseFloat(cur.getAttribute("y1") || "0");
          const x2 = parseFloat(cur.getAttribute("x2") || "0");
          const y2 = parseFloat(cur.getAttribute("y2") || "0");
          if (Math.abs(x1 - x2) > 1 && Math.abs(y1 - y2) > 1) isNc = true;
          symEls.push(cur);
        } else if (tag === "rect") {
          const rx = parseFloat(cur.getAttribute("rx") || "0");
          if (rx > 0) symEls.push(cur); // Inline analog contact pill
        }
        cur = cur.previousElementSibling;
        steps++;
      }
      for (const el of symEls) {
        el.setAttribute("data-sim-lad-contact", simId);
        el.setAttribute("data-sim-lad-neg", isNc ? "1" : "0");
      }
    }

    // 2. Bind each <g class="lad-net"> target FB box or output coil
    const nets = Array.from(svg.querySelectorAll("g.lad-net"));
    for (const net of nets) {
      const bannerText = net.querySelector("text");
      const titleStr = bannerText ? (bannerText.textContent || "").trim() : "";
      const m = /^Network\s+\d+:\s*([^\s(]+)/i.exec(titleStr);
      if (!m) continue;
      const targetSimId = resolveSimIdFromToken(m[1], diagram, idMap);
      if (!targetSimId) continue;

      const children = Array.from(net.children);
      // Skip banner rect (children[0]) and banner text (children[1])
      for (let i = 2; i < children.length; i++) {
        const el = children[i];
        const tag = el.tagName.toLowerCase();
        if (tag === "rect") {
          const w = parseFloat(el.getAttribute("width") || "0");
          const h = parseFloat(el.getAttribute("height") || "0");
          const rx = parseFloat(el.getAttribute("rx") || "0");
          if (w >= 110 && h > 24) {
            el.setAttribute("data-sim-lad-box", targetSimId);
          } else if (w >= 110 && h <= 24) {
            el.setAttribute("data-sim-lad-hdr", targetSimId);
          } else if (rx > 0 && w >= 60) {
            el.setAttribute("data-sim-lad-pill", targetSimId);
          }
        } else if (tag === "path") {
          const d = el.getAttribute("d") || "";
          if (d.includes("Q")) {
            el.setAttribute("data-sim-lad-coil", targetSimId);
          } else {
            el.setAttribute("data-sim-lad-rung", targetSimId);
          }
        } else if (tag === "line") {
          const sw = parseFloat(el.getAttribute("stroke-width") || "0");
          if (sw < 2.4 && !el.hasAttribute("data-sim-lad-contact")) {
            const x2 = parseFloat(el.getAttribute("x2") || "0");
            if (x2 >= 900) el.setAttribute("data-sim-lad-coil", targetSimId);
            else el.setAttribute("data-sim-lad-rung", targetSimId);
          }
        }
      }
    }
  }

  function ensureIframeSimBindings() {
    let doc = null;
    try {
      doc = viewer && viewer.contentDocument;
    } catch (_) {
      return null;
    }
    if (!doc || !doc.body || !currentProgramData) return doc;

    if (!doc.getElementById("open-zba-sim-style") && doc.head) {
      const styleEl = doc.createElement("style");
      styleEl.id = "open-zba-sim-style";
      styleEl.textContent = SIM_IFRAME_CSS;
      doc.head.appendChild(styleEl);
    }

    if (doc.documentElement.getAttribute("data-sim-bound") === "1") return doc;
    const diagEntries = buildDiagramIdMaps(currentProgramData);
    if (diagEntries.length === 0) {
      doc.documentElement.setAttribute("data-sim-bound", "1");
      return doc;
    }

    const makeDiagramMatcher = () => {
      const used = new Set();
      return (title, fallbackIdx) => {
        const clean = String(title || "").trim();
        const byExact = diagEntries.find((entry) =>
          !used.has(entry.index) && entry.diagram && entry.diagram.name === clean);
        if (byExact) {
          used.add(byExact.index);
          return byExact;
        }
        if (fallbackIdx >= 0 && fallbackIdx < diagEntries.length && !used.has(diagEntries[fallbackIdx].index)) {
          used.add(diagEntries[fallbackIdx].index);
          return diagEntries[fallbackIdx];
        }
        return null;
      };
    };
    const matchClassicDiagram = makeDiagramMatcher();
    const matchCompactDiagram = makeDiagramMatcher();

    const isLogicBadge = (svg) => {
      const hdrTexts = svg ? svg.querySelectorAll("g.svg-hdr text") : [];
      const badge = hdrTexts.length > 1 ? (hdrTexts[hdrTexts.length - 1].textContent || "").trim().toUpperCase() : "";
      return badge === "FBD" || badge === "LAD" || badge === "UDF";
    };

    // Bind Classic cards
    let classicLogicIdx = 0;
    const udfSummaryCount = Array.isArray(currentProgramData.udfs) ? currentProgramData.udfs.length : 0;
    let skippedUdfSummaries = 0;
    for (const card of Array.from(doc.querySelectorAll("#tab-blocks .card[data-diagram-name]"))) {
      const nativeSvg = card.querySelector(".svg-view-native svg");
      if (!nativeSvg || !isLogicBadge(nativeSvg)) continue;
      const hdrTexts = nativeSvg.querySelectorAll("g.svg-hdr text");
      const badge = hdrTexts.length > 1 ? (hdrTexts[hdrTexts.length - 1].textContent || "").trim().toUpperCase() : "";
      if (badge === "UDF" && skippedUdfSummaries < udfSummaryCount) {
        skippedUdfSummaries++;
        continue;
      }
      const entry = matchClassicDiagram(card.getAttribute("data-diagram-name"), classicLogicIdx++);
      if (!entry) continue;
      card.setAttribute("data-sim-diagram-index", String(entry.index));
      for (const fbdSvg of Array.from(card.querySelectorAll("svg.fbd-svg"))) {
        bindFbdSvg(fbdSvg, entry.diagram, entry.idMap);
      }
      for (const ladSvg of Array.from(card.querySelectorAll("svg.lad-svg"))) {
        bindLadSvg(ladSvg, entry.diagram, entry.idMap);
      }
    }

    // Bind Compact cards
    let compactLogicIdx = 0;
    let skippedCompactUdf = 0;
    for (const card of Array.from(doc.querySelectorAll("#compact-blocks .compact-block-card"))) {
      const svg = card.querySelector("svg");
      if (!svg || !isLogicBadge(svg)) continue;
      const badgeEl = card.querySelector(".compact-block-head .badge");
      const badge = badgeEl ? (badgeEl.textContent || "").trim().toUpperCase() : "";
      if (badge === "UDF" && skippedCompactUdf < udfSummaryCount) {
        skippedCompactUdf++;
        continue;
      }
      const titleEl = card.querySelector(".compact-block-head .mono");
      const entry = matchCompactDiagram(titleEl ? titleEl.textContent : "", compactLogicIdx++);
      if (!entry) continue;
      card.setAttribute("data-sim-diagram-index", String(entry.index));
      if (svg.classList.contains("fbd-svg")) bindFbdSvg(svg, entry.diagram, entry.idMap);
      if (svg.classList.contains("lad-svg")) bindLadSvg(svg, entry.diagram, entry.idMap);
    }

    doc.documentElement.setAttribute("data-sim-bound", "1");
    return doc;
  }

  function bindIframeDiagramClicks(doc) {
    if (!doc || !doc.documentElement || doc.documentElement.getAttribute("data-sim-diagram-click-bound") === "1") return;
    doc.documentElement.setAttribute("data-sim-diagram-click-bound", "1");
    doc.addEventListener("click", (ev) => {
      const target = ev.target && ev.target.closest
        ? ev.target.closest("[data-jump-diagram], .be-item[data-target-card], .compact-block-card")
        : null;
      if (!target) return;
      let card = null;
      const jumpName = target.getAttribute("data-jump-diagram");
      if (jumpName) {
        card = Array.from(doc.querySelectorAll("[data-diagram-name]"))
          .find((el) => el.getAttribute("data-diagram-name") === jumpName) || null;
      } else if (target.getAttribute("data-target-card")) {
        card = doc.getElementById(target.getAttribute("data-target-card"));
      } else if (target.classList && target.classList.contains("compact-block-card")) {
        card = target;
      }
      if (!card) return;
      const indexAttr = card.getAttribute("data-sim-diagram-index");
      if (indexAttr === null || indexAttr === "") return;
      const index = Number(indexAttr);
      if (Number.isInteger(index)) selectSimDiagramByIndex(index);
    });
  }

  function isOutputEnergized(val) {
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

  function clearSimHighlightClasses(doc) {
    if (!doc || !doc.body) return;
    for (const cls of SIM_HIGHLIGHT_CLASSES) {
      for (const el of Array.from(doc.querySelectorAll("." + cls))) {
        el.classList.remove(cls);
      }
    }
  }

  function clearIframeSimVisuals() {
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

  function renderLcdRowsHtml(rows, cols, lines) {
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

  function getSimStrings() {
    if (simPanelController && typeof simPanelController.getStrings === "function") {
      return simPanelController.getStrings(root.lang);
    }
    const defaults = (window.SimPanel && window.SimPanel.DEFAULT_I18N) || {};
    return defaults[root.lang] || defaults.en || { simIdleLcd: "RUN · NO ACTIVE MSG", simLcd: "LOGO! LCD Preview" };
  }

  function syncIframeLcd(doc, snap) {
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

  function applySimSnapshotToIframe(snap) {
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

  function hasConfiguredBacklights(engine) {
    if (!engine || !Array.isArray(engine.blocks)) return false;
    const blSet = new Set(["M8", "M25", "M26", "M27", "M28", "M29", "M30", "M31"]);
    return engine.blocks.some((b) => blSet.has(String(b.id || "").toUpperCase()));
  }

  function ensureCustomLcdGroup(host, t) {
    let grp = host.querySelector("#sim-group-lcd");
    if (grp) return grp;
    grp = document.createElement("div");
    grp.className = "sim-group sim-lcd-group";
    grp.id = "sim-group-lcd";
    const head = document.createElement("div");
    head.className = "sim-lcd-head";
    const title = document.createElement("span");
    title.className = "sim-group-title";
    title.setAttribute("data-sim-i18n", "simLcd");
    title.textContent = t.simLcd || "LOGO! LCD Preview";
    const blBadge = document.createElement("span");
    blBadge.className = "sim-lcd-bl";
    blBadge.id = "sim-lcd-backlight";
    blBadge.textContent = "DEFAULT";
    head.appendChild(title);
    head.appendChild(blBadge);
    const screen = document.createElement("div");
    screen.className = "sim-lcd-screen";
    screen.id = "sim-lcd-screen";
    grp.appendChild(head);
    grp.appendChild(screen);
    host.appendChild(grp);
    return grp;
  }

  function handleHighlightDiagram(snapshot) {
    if (!snapshot || !simPanelController || !simPanelController.isActive()) {
      clearIframeSimVisuals();
      return;
    }
    applySimSnapshotToIframe(snapshot);
  }

  function handleCustomView(snapshot) {
    const host = document.getElementById("sim-custom-view");
    if (!snapshot) {
      if (host) host.innerHTML = "";
      return;
    }
    const engine = simPanelController ? simPanelController.getEngine() : null;
    const t = getSimStrings();
    const lcd = snapshot.lcd;
    if (host) {
      const showLcd = Boolean(lcd && (
        (Array.isArray(lcd.messages) && lcd.messages.length > 0) ||
        hasConfiguredBacklights(engine)
      ));
      if (!showLcd) {
        host.innerHTML = "";
      } else {
        const grp = ensureCustomLcdGroup(host, t);
        const title = grp.querySelector(".sim-group-title");
        if (title) title.textContent = t.simLcd || "LOGO! LCD Preview";
        const lcdScreen = document.getElementById("sim-lcd-screen");
        const lcdBl = document.getElementById("sim-lcd-backlight");
        if (lcdScreen) {
          const tint = LCD_TINTS[lcd.backlight] || LCD_TINTS.default;
          lcdScreen.style.setProperty("--sim-lcd-tint", tint);
          if (lcdBl) lcdBl.textContent = String(lcd.backlight || "default").toUpperCase();
          const rawLines = lcd.active && lcd.lines.length > 0 ? lcd.lines : [t.simIdleLcd];
          const formatted = [];
          for (let r = 0; r < 4; r++) {
            formatted.push(String(rawLines[r] || "").slice(0, 20).padEnd(20, " "));
          }
          lcdScreen.textContent = formatted.join("\n");
        }
      }
    }
    let doc = null;
    try {
      doc = viewer && viewer.contentDocument;
    } catch (_) {}
    if (doc && doc.body) syncIframeLcd(doc, snapshot);
  }

  if (window.SimPanel && typeof window.SimPanel.createSimPanel === "function") {
    simPanelController = window.SimPanel.createSimPanel({
      document: document,
      window: window,
      lang: root.lang,
      i18n: {
        en: { simMarkers: "Markers / Backlight", simLcd: "LOGO! LCD Preview" },
        es: { simMarkers: "Marcas / Luz LCD", simLcd: "Vista LCD LOGO!" },
      },
      analogUnsupportedOps: new Set([
        "PI", "ARAMP", "AFILT", "AVG", "MAX/MIN", "NAI", "NAQ", "F2I", "I2F",
      ]),
      createEngine: () => {
        if (!window.OpenLoguitoSim || typeof window.OpenLoguitoSim.loadLogoProgram !== "function") {
          return null;
        }
        return window.OpenLoguitoSim.loadLogoProgram(buildScopedProgramData());
      },
      onHighlightDiagram: handleHighlightDiagram,
      onCustomView: handleCustomView,
    });
  }

  if (simDiagramSelect) {
    simDiagramSelect.addEventListener("change", () => {
      const index = Number(simDiagramSelect.value);
      if (Number.isInteger(index)) selectSimDiagramByIndex(index);
    });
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
    const simDiagLabel = document.getElementById("lbl-sim-diagram");
    if (simDiagLabel) simDiagLabel.textContent = t.simDiagram;
    if (simDiagramSelect) simDiagramSelect.setAttribute("aria-label", t.simDiagram);
    if (simPanelController) simPanelController.setLang(lang);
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
    const gen = ++loadGeneration;
    if (simPanelController) simPanelController.deactivate();
    currentProgramData = null;
    resetSimDiagramSelection();
    setStatus("");
    currentExports = {
      name: demo.id,
      urls: { html: demo.html, json: demo.json, csv: demo.csv, st: demo.st },
    };
    exportSel.disabled = false;
    exportSel.value = "";

    const htmlPromise = fetch(demo.html, { cache: "no-store" }).then((res) => res.text());
    const jsonPromise = demo.json
      ? fetch(demo.json, { cache: "no-store" }).then((res) => (res.ok ? res.json() : null)).catch(() => null)
      : Promise.resolve(null);

    Promise.all([htmlPromise, jsonPromise])
      .then(([htmlText, parsedJson]) => {
        if (gen !== loadGeneration) return;
        currentProgramData = parsedJson;
        resetSimDiagramSelection();
        setViewerHtml(htmlText);
      })
      .catch(() => {
        if (gen !== loadGeneration) return;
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
          s.crossOrigin = "anonymous";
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
    const gen = ++loadGeneration;
    if (simPanelController) simPanelController.deactivate();
    currentProgramData = null;
    resetSimDiagramSelection();
    const t = I18N[root.lang] || I18N.en;
    let py = null;
    let inPath = null;
    try {
      py = await ensurePyodide();
      if (gen !== loadGeneration) return;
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
      if (gen !== loadGeneration) return;
      const res = JSON.parse(resJson);
      currentExports = {
        name: res.name,
        html: res.html,
        json: res.json,
        csv: res.csv,
        st: res.st,
      };
      try {
        currentProgramData = JSON.parse(res.json);
      } catch (_) {
        currentProgramData = null;
      }
      resetSimDiagramSelection();
      demoSel.value = "";
      exportSel.disabled = false;
      exportSel.value = "";
      setStatus("");
      setViewerHtml(res.html);
    } catch (err) {
      if (gen !== loadGeneration) return;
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
