SIM_CHECK_PART_1 = r"""
(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errors = [];

  const rgbParts = (value) => {
    const nums = String(value || "").match(/[0-9.]+/g);
    if (!nums || nums.length < 3) return null;
    return { r: Number(nums[0]), g: Number(nums[1]), b: Number(nums[2]) };
  };
  const relLuminance = (c) => {
    const channel = (v) => {
      const s = v / 255;
      return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b);
  };
  const contrastRatio = (fg, bg) => {
    const l1 = relLuminance(fg);
    const l2 = relLuminance(bg);
    const hi = Math.max(l1, l2);
    const lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  };

  const checkSimLcd = (label, themeName) => {
    const screen = document.getElementById("sim-lcd-screen");
    if (!screen) {
      errors.push(`${label}: missing #sim-lcd-screen mini-LCD preview`);
      return;
    }
    const st = getComputedStyle(screen);
    const fg = rgbParts(st.color);
    const bg = rgbParts(st.backgroundColor);
    const border = rgbParts(st.borderTopColor);
    if (!fg || !bg || !border) {
      errors.push(`${label}: cannot parse mini-LCD screen colors`);
    } else {
      const ratio = contrastRatio(fg, bg);
      if (ratio < 4.5) {
        errors.push(`${label}: mini-LCD screen contrast ${ratio.toFixed(2)} < 4.5 (${st.color} on ${st.backgroundColor})`);
      }
      if (relLuminance(bg) < 0.5) {
        errors.push(`${label}: mini-LCD tint should remain light (${st.backgroundColor})`);
      }
      if (relLuminance(border) > 0.05) {
        errors.push(`${label}: mini-LCD physical frame should remain dark (${st.borderTopColor})`);
      }
    }
    const group = screen.closest(".sim-group");
    if (group) {
      const gst = getComputedStyle(group);
      const gbg = rgbParts(gst.backgroundColor);
      if (!gbg) {
        errors.push(`${label}: cannot parse mini-LCD group background`);
      } else if (themeName === "dark" && relLuminance(gbg) > 0.15) {
        errors.push(`${label}: Dark mini-LCD group background not dark (${gst.backgroundColor})`);
      } else if (themeName === "light" && relLuminance(gbg) < 0.6) {
        errors.push(`${label}: Light mini-LCD group background not light (${gst.backgroundColor})`);
      }
    }
  };

  async function selectDemo(demoId) {
    const demoSel = document.getElementById("demo-select");
    demoSel.value = demoId;
    demoSel.dispatchEvent(new Event("change", { bubbles: true }));
    const iframe = document.getElementById("viewer");
    await wait(120);
    for (let i = 0; i < 40; i++) {
      try {
        if (iframe && iframe.contentDocument && iframe.contentDocument.readyState === "complete" &&
            iframe.contentDocument.body && iframe.contentDocument.body.children.length > 0) {
          break;
        }
      } catch (_) {}
      await wait(50);
    }
    await wait(80);
    return iframe.contentDocument;
  }

  function checkOverflow(label) {
    const docEl = document.documentElement;
    if (docEl.scrollWidth > docEl.clientWidth + 1) {
      errors.push(`${label} outer overflow: ${docEl.scrollWidth} > ${docEl.clientWidth}`);
    }
    const idoc = document.getElementById("viewer")?.contentDocument;
    if (idoc && idoc.documentElement && idoc.documentElement.scrollWidth > idoc.documentElement.clientWidth + 1) {
      errors.push(`${label} inner overflow: ${idoc.documentElement.scrollWidth} > ${idoc.documentElement.clientWidth}`);
    }
  }

  async function checkExports(label) {
    const expSel = document.getElementById("export-select");
    if (!expSel) {
      errors.push(`${label}: missing #export-select`);
      return;
    }
    const opts = Array.from(expSel.options).map((o) => o.value);
    for (const kind of ["html", "json", "csv", "st"]) {
      if (!opts.includes(kind)) errors.push(`${label}: export-select missing option ${kind}`);
    }
    if (expSel.disabled) errors.push(`${label}: export-select unexpectedly disabled`);
    const proto = window.HTMLAnchorElement && window.HTMLAnchorElement.prototype;
    const origClick = proto && proto.click;
    if (!proto || typeof origClick !== "function") {
      errors.push(`${label}: cannot intercept anchor downloads`);
      return;
    }
    const captured = [];
    proto.click = function () {
      captured.push({ href: this.href || "", download: this.download || "" });
    };
    try {
      for (const kind of ["html", "csv"]) {
        const before = captured.length;
        expSel.value = kind;
        expSel.dispatchEvent(new Event("change", { bubbles: true }));
        await wait(30);
        const added = captured.slice(before);
        if (added.length === 0) {
          errors.push(`${label}: export ${kind} did not trigger a download`);
          continue;
        }
        const item = added[added.length - 1];
        if (!item.href || !item.download) {
          errors.push(`${label}: export ${kind} missing href/download`);
          continue;
        }
        try {
          const resp = await fetch(item.href, { cache: "no-store" });
          const text = await resp.text();
          if (!resp.ok || !text.trim()) {
            errors.push(`${label}: export ${kind} produced empty/invalid content`);
          } else if (kind === "html" && !text.toLowerCase().includes("<!doctype html>")) {
            errors.push(`${label}: export html missing doctype`);
          } else if (kind === "csv" && !text.includes(",")) {
            errors.push(`${label}: export csv missing delimiter`);
          }
        } catch (e) {
          errors.push(`${label}: export ${kind} fetch failed: ${e}`);
        }
      }
    } finally {
      proto.click = origClick;
    }
  }

  // Ensure Light + EN + Classic baseline
  if (document.documentElement.getAttribute("data-theme") !== "light") {
    document.getElementById("btn-theme").click();
  }
  if (document.documentElement.lang !== "en") {
    document.getElementById("btn-lang-en").click();
  }
  if (document.documentElement.getAttribute("data-layout") !== "classic") {
    document.getElementById("btn-layout-classic").click();
  }
  await wait(80);

  const btnSim = document.getElementById("btn-sim-toggle");
  const simPanel = document.getElementById("sim-panel");
  const btnRun = document.getElementById("btn-sim-run");
  const btnStep = document.getElementById("btn-sim-step");
  const btnReset = document.getElementById("btn-sim-reset");
  const scanEl = document.getElementById("sim-scan-count");
  const timeEl = document.getElementById("sim-time-ms");

  if (!btnSim || !simPanel || !btnRun || !btnStep || !btnReset) {
    return { ok: false, errors: ["Simulate controls missing from index.html"] };
  }

  // 1. motor_starter_kop: verify real LAD rungs (no fallback), derived FBD wires, valid ST, seal-in latch
  let idoc = await selectDemo("motor_starter_kop");
  if ((idoc.body.textContent || "").toLowerCase().includes("could not be reconstructed")) {
    errors.push("motor_starter_kop: LAD fallback error message should not appear on wired KOP demo");
  }
  const kopLad = idoc.querySelector(".lad-svg");
  if (!kopLad) {
    errors.push("motor_starter_kop: expected real .lad-svg ladder rungs");
  } else {
    const ladText = kopLad.textContent || "";
    if (!ladText.includes("Network 1:") || !ladText.includes("Network 3:")) {
      errors.push("motor_starter_kop: expected reconstructed IEC LAD networks 1-3");
    }
  }
  const kopFbd = idoc.querySelector(".svg-view-alt svg.fbd-svg");
  if (!kopFbd) {
    errors.push("motor_starter_kop: expected derived .fbd-svg view");
  } else if (!kopFbd.querySelector('path[stroke*="svg-wire"], line[stroke*="svg-wire"]')) {
    errors.push("motor_starter_kop: derived FBD has no visible wires");
  }
  const kopSt = idoc.querySelector(".svg-view-st pre.code-well code");
  if (!kopSt) {
    errors.push("motor_starter_kop: expected ST code view");
  } else {
    const stText = kopSt.textContent || "";
    if (!stText.includes("PROGRAM MotorStarterLadder") ||
        !stText.includes("Q1 := ((I1 OR Q1) AND NOT (I2)) AND NOT (I3);") ||
        !stText.includes("Q2 := Q1;") || !stText.includes("Q3 := I3;")) {
      errors.push("motor_starter_kop: ST view missing valid boolean equations");
    }
    if (stText.includes("I1 : Q1") || /\bI1\s*\(\s*\)\s*;/.test(stText)) {
      errors.push("motor_starter_kop: ST view contains invalid KOP lowering output");
    }
  }
  btnSim.click();
  await wait(60);
  if (simPanel.hidden) errors.push("motor_starter_kop: sim-panel did not open");
  const motorPicker = document.getElementById("sim-diagram-picker");
  if (!motorPicker || motorPicker.hidden !== true) {
    errors.push("motor_starter_kop: single-diagram #sim-diagram-picker must stay hidden");
  }
  checkOverflow("motor_starter_kop sim open");

  const i1Btn = document.querySelector('[data-sim-input="I1"]');
  const i2Btn = document.querySelector('[data-sim-input="I2"]');
  const i3Btn = document.querySelector('[data-sim-input="I3"]');
  const q1Pill = document.querySelector('[data-sim-output="Q1"]');
  const q2Pill = document.querySelector('[data-sim-output="Q2"]');
  const q3Pill = document.querySelector('[data-sim-output="Q3"]');
  if (!i1Btn || !i2Btn || !i3Btn || !q1Pill || !q2Pill || !q3Pill) {
    errors.push("motor_starter_kop: missing auto-generated I1/I2/I3 inputs or Q1/Q2/Q3 outputs");
  } else {
    if (!q1Pill.textContent.includes("Q1: 0") || !q2Pill.textContent.includes("Q2: 0") || !q3Pill.textContent.includes("Q3: 0")) {
      errors.push(`motor_starter_kop: expected initial Q1/Q2/Q3 = 0, got '${q1Pill.textContent}'/'${q2Pill.textContent}'/'${q3Pill.textContent}'`);
    }
    // Start (I1 ON) -> Step: Q1 & Q2 turn ON
    i1Btn.click();
    btnStep.click();
    await wait(40);
    if (scanEl.textContent !== "1" || timeEl.textContent !== "50 ms") {
      errors.push(`motor_starter_kop: step expected 1 / 50 ms, got ${scanEl.textContent} / ${timeEl.textContent}`);
    }
    if (!q1Pill.classList.contains("on") || !q2Pill.classList.contains("on") || q3Pill.classList.contains("on")) {
      errors.push(`motor_starter_kop: expected Q1=1, Q2=1, Q3=0 after I1+Step`);
    }
    // Release Start (I1 OFF) -> Step: Q1 & Q2 stay latched ON
    i1Btn.click();
    btnStep.click();
"""
