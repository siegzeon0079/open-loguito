"use strict";
  const ensureIframeSimBindings = function ensureIframeSimBindings() {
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

  const bindIframeDiagramClicks = function bindIframeDiagramClicks(doc) {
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
