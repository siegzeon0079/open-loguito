DEMO_CHECK_PART_1 = r"""
(async () => {
  const wait = (ms) => new Promise(r => setTimeout(r, ms));
  const mode = __MODE_JSON__;
  const demoId = __DEMO_ID_JSON__;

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

  const demoSel = document.getElementById("demo-select");
  if (demoSel && demoSel.value !== demoId) {
    demoSel.value = demoId;
    demoSel.dispatchEvent(new Event("change", { bubbles: true }));
    await wait(250);
  }

  const iframe = document.getElementById("viewer");
  for (let i = 0; i < 40; i++) {
    try {
      if (iframe && iframe.contentDocument && iframe.contentDocument.readyState === "complete" &&
          iframe.contentDocument.body && iframe.contentDocument.body.children.length > 0) {
        break;
      }
    } catch (_) {}
    await wait(50);
  }

  if (mode.theme !== document.documentElement.getAttribute("data-theme")) {
    document.getElementById("btn-theme").click();
  }
  if (mode.layout !== document.documentElement.getAttribute("data-layout")) {
    document.getElementById("btn-layout-" + mode.layout).click();
  }
  if (mode.lang !== document.documentElement.lang) {
    document.getElementById("btn-lang-" + mode.lang).click();
  }
  await wait(120);

  const errors = [];
  const docEl = document.documentElement;
  if (docEl.scrollWidth > docEl.clientWidth + 1) {
    errors.push(`outer overflow: ${docEl.scrollWidth} > ${docEl.clientWidth}`);
  }
  if (docEl.getAttribute("data-theme") !== mode.theme) {
    errors.push(`theme mismatch: ${docEl.getAttribute("data-theme")} != ${mode.theme}`);
  }
  if (docEl.getAttribute("data-layout") !== mode.layout) {
    errors.push(`layout mismatch: ${docEl.getAttribute("data-layout")} != ${mode.layout}`);
  }
  if (docEl.lang !== mode.lang) {
    errors.push(`lang mismatch: ${docEl.lang} != ${mode.lang}`);
  }

  const idoc = iframe && iframe.contentDocument;
  if (!idoc || !idoc.body) {
    errors.push("iframe document missing");
  } else {
    const diagBtn = idoc.querySelector('[data-tab="tab-blocks"]');
    if (diagBtn && !diagBtn.classList.contains("active")) {
      errors.push("Blocks & Diagrams tab is not active by default");
    }
    const tabBtns = Array.from(idoc.querySelectorAll(".tab-btn"));
    if (tabBtns.length !== 7) {
      errors.push(`expected 7 tabs, got ${tabBtns.length}`);
    }
    if (diagBtn) diagBtn.click();
    await wait(60);
    const svgs = idoc.querySelectorAll("svg");
    if (svgs.length === 0) {
      errors.push("no SVG rendered in Diagrams tab");
    }
    svgs.forEach((svg, idx) => {
      const vb = (svg.getAttribute("viewBox") || "").split(/\s+/).map(Number);
      if (vb.length !== 4 || vb[2] <= 0 || vb[3] <= 0) {
        errors.push(`svg[${idx}] invalid viewBox`);
      }
    });
    const innerFooter = idoc.querySelector(".footer");
    if (innerFooter && getComputedStyle(innerFooter).display !== "none") {
      errors.push("inner footer not hidden when embedded");
    }
    const innerControls = idoc.querySelector(".header-controls");
    if (innerControls && getComputedStyle(innerControls).display !== "none") {
      errors.push("inner header controls not hidden when embedded");
    }
    const innerH1 = idoc.querySelector(".top-header .brand h1");
    const innerMeta = idoc.querySelector(".top-header .brand .meta");
    const kpiBar = idoc.getElementById("kpi-bar");
    if (!innerH1 || parseFloat(getComputedStyle(innerH1).fontSize) !== 20) {
      errors.push(`inner header h1 expected 20px, got ${innerH1 ? getComputedStyle(innerH1).fontSize : "missing"}`);
    }
    if (!innerMeta || !(innerMeta.textContent || "").includes("ISA-101")) {
      errors.push("inner header .meta missing ISA-101 dossier line");
    }
    if (!kpiBar || getComputedStyle(kpiBar).display === "none") {
      errors.push("inner .kpis bar missing or hidden when embedded");
    } else {
      const kText = kpiBar.textContent || "";
      if (!kText.includes("!") || !kText.includes("▲") || !kText.includes("◆")) {
        errors.push(`inner .kpis missing severity icons: ${kText}`);
      }
    }
    const be = idoc.querySelector(".block-explorer");
    if (!be) {
      errors.push("Block Explorer sidebar missing in Diagrams tab");
    } else {
      const beItems = be.querySelectorAll(".be-item");
      if (beItems.length === 0) {
        errors.push("Block Explorer has 0 items");
      } else {
        const firstRow = beItems[0];
        const children = firstRow.children;
        if (children.length < 2 || !children[0].classList.contains("be-name") || !children[1].classList.contains("be-badge")) {
          errors.push("Block Explorer row order expected .be-name left, .be-badge right");
        }
        if (getComputedStyle(firstRow).justifyContent !== "space-between") {
          errors.push(`Block Explorer row expected space-between, got ${getComputedStyle(firstRow).justifyContent}`);
        }
      }
      if (demoId === "pump_control_fbd" && mode.name === "Light") {
        const filterInput = idoc.getElementById("be-filter");
        if (filterInput) {
          filterInput.value = "PressureLoop";
          filterInput.dispatchEvent(new Event("input", { bubbles: true }));
          const visible = Array.from(beItems).filter(el => el.style.display !== "none").length;
          if (visible !== 1) {
            errors.push(`Block Explorer filter expected 1 match for PressureLoop, got ${visible}`);
          }
          filterInput.value = "";
          filterInput.dispatchEvent(new Event("input", { bubbles: true }));
        }
      }
    }
    if (mode.layout === "compact") {
      const compactShell = idoc.getElementById("compact-shell");
      const compactSidebar = idoc.querySelector(".compact-sidebar");
      const compactMain = idoc.querySelector(".compact-main");
      const classicTabBar = idoc.querySelector(".tab-bar");
      const iw = iframe.clientWidth || 1368;
      if (!compactShell || getComputedStyle(compactShell).display !== "grid") {
        errors.push(`compact-shell expected display:grid, got ${compactShell ? getComputedStyle(compactShell).display : "missing"}`);
      }
      if (classicTabBar && getComputedStyle(classicTabBar).display !== "none") {
        errors.push("classic .tab-bar should be hidden in Compact mode");
      }
      const sbW = compactSidebar ? compactSidebar.getBoundingClientRect().width : 0;
      if (sbW < 180 || sbW > 260) {
        errors.push(`compact-sidebar expected ~220px, got ${Math.round(sbW)}px`);
      }
      const mainW = compactMain ? compactMain.getBoundingClientRect().width : 0;
      if (mainW < iw * 0.70) {
        errors.push(`compact-main collapsed: ${Math.round(mainW)} < ${Math.round(iw * 0.70)}`);
      }
      const compactThemeBtn = idoc.getElementById("compact-theme-toggle");
      if (compactThemeBtn && getComputedStyle(compactThemeBtn).display !== "none") {
        errors.push("compact-theme-toggle should be hidden when embedded");
      }
      const compactSvg = compactMain && compactMain.querySelector("svg");
      if (compactSvg && compactSvg.getBoundingClientRect().width < 400) {
        errors.push(`compact SVG shrunk: ${Math.round(compactSvg.getBoundingClientRect().width)} < 400`);
      }
      const compactShellH = document.querySelector(".shell-header")?.getBoundingClientRect().height || 0;
      if (Math.abs(compactShellH - 49) > 1) {
        errors.push(`compact outer shell header expected 49px, got ${compactShellH}px`);
      }
    }
    if (mode.lang === "es") {
      const outerClassic = document.getElementById("btn-layout-classic")?.textContent?.trim();
      const outerCompact = document.getElementById("btn-layout-compact")?.textContent?.trim();
      if (outerClassic !== "Clásico" || outerCompact !== "Compacto") {
        errors.push(`outer layout buttons not translated in ES: '${outerClassic}' / '${outerCompact}'`);
      }
      const bodyText = idoc.body.innerText || "";
      if (bodyText.includes("Download SVG")) {
        errors.push("untranslated 'Download SVG' in ES mode");
      }
      if (bodyText.includes("Save PNG") || bodyText.includes("Copy PNG")) {
        errors.push("untranslated Save/Copy PNG in ES mode");
      }
      const kpiEsText = (idoc.getElementById("kpi-bar")?.textContent || "");
      for (const reqEs of ["Bloques", "Símbolos", "Conexiones", "Errores", "Advertencias"]) {
        if (!kpiEsText.includes(reqEs)) {
          errors.push(`missing ES KPI label '${reqEs}' in '${kpiEsText}'`);
        }
      }
      const fitBtn = idoc.querySelector('[data-zoom="fit"]');
      if (fitBtn && (fitBtn.textContent || "").trim() !== "Ajustar") {
        errors.push(`Fit button not translated to 'Ajustar' in ES: '${fitBtn.textContent}'`);
      }
      const ovBtn = idoc.querySelector('[data-tab="tab-lint"]');
      if (ovBtn) ovBtn.click();
      await wait(30);
      const ovText = idoc.body.innerText || "";
      if (ovText.includes("Project Summary")) {
        errors.push("untranslated 'Project Summary' in ES mode");
      }
      if (diagBtn) diagBtn.click();
    }
    if (demoId === "pump_control_fbd") {
      const bezel = idoc.querySelector("#tab-hmi .hmi-bezel-card") || idoc.querySelector(".hmi-bezel-card");
      if (!bezel) {
        errors.push("pump_control_fbd: missing .hmi-bezel-card HMI preview");
      } else {
        const isLight = mode.theme === "light";
        const cardSt = getComputedStyle(bezel);
        const cardFg = rgbParts(cardSt.color);
        const cardBg = rgbParts(cardSt.backgroundColor);
        const cardBorder = rgbParts(cardSt.borderTopColor);
        if (!cardFg || !cardBg) {
          errors.push("pump_control_fbd: cannot parse .hmi-bezel-card colors");
        } else {
          const cardRatio = contrastRatio(cardFg, cardBg);
          if (cardRatio < 4.5) {
            errors.push(
"""
