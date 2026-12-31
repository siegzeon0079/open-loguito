"use strict";
  const bindFbdSvg = function bindFbdSvg(svg, diagram, idMap) {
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

  const resolveSimIdFromToken = function resolveSimIdFromToken(token, diagram, idMap) {
    if (!token) return "";
    const low = String(token).trim().toLowerCase();
    if (idMap.has(low)) return idMap.get(low);
    const blocks = Array.isArray(diagram.blocks) ? diagram.blocks : [];
    const byName = blocks.find((b) => b && b.name && String(b.name).trim().toLowerCase() === low);
    if (byName) return idMap.get(String(byName.id).toLowerCase()) || String(byName.id);
    return String(token).trim();
  }
