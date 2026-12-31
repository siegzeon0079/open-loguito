"use strict";
  const bindLadSvg = function bindLadSvg(svg, diagram, idMap) {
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
      // A native NC_CONTACT block output is already the evaluated power flow
      // (upstream && !operand); only FBD-derived negated contacts that point at a
      // raw signal need the highlight to invert the bound output.
      const blocks = Array.isArray(diagram && diagram.blocks) ? diagram.blocks : [];
      const bound = blocks.find((b) => b && idMap.get(String(b.id).toLowerCase()) === simId);
      const nativeNc = Boolean(bound) && String(bound.opcode || "").toUpperCase() === "NC_CONTACT";
      for (const el of symEls) {
        el.setAttribute("data-sim-lad-contact", simId);
        el.setAttribute("data-sim-lad-neg", isNc && !nativeNc ? "1" : "0");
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
