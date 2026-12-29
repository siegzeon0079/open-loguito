"""Pure-stdlib headless Chromium visual verification gate (1368x768) for open-loguito.

Serves ``web/`` locally on an ephemeral port, launches headless Chrome/Chromium
with ``--remote-debugging-port``, drives it over a minimal stdlib RFC 6455
WebSocket CDP client, and asserts across all 5 demos x 5 modes
(Light, Dark, ES, Classic, Compact = 25/25):
- 0 JS exceptions and 0 console errors
- 0px horizontal overflow on outer shell and inner dossier
- Theme / lang / layout toggles and demo switching work
- Positive SVG viewBox bounds
"""

from __future__ import annotations

import base64
import functools
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"
VIEWPORT_W = 1368
VIEWPORT_H = 768

MODES = [
    {"name": "Light", "theme": "light", "lang": "en", "layout": "classic"},
    {"name": "Dark", "theme": "dark", "lang": "en", "layout": "classic"},
    {"name": "ES", "theme": "light", "lang": "es", "layout": "classic"},
    {"name": "Classic", "theme": "light", "lang": "en", "layout": "classic"},
    {"name": "Compact", "theme": "light", "lang": "en", "layout": "compact"},
]

_CHECK_SCRIPT = """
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
      const vb = (svg.getAttribute("viewBox") || "").split(/\\s+/).map(Number);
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
              `pump_control_fbd: .hmi-bezel-card text contrast ${cardRatio.toFixed(2)} < 4.5 ` +
              `(${cardSt.color} on ${cardSt.backgroundColor}) in ${mode.name}`
            );
          }
          if (isLight) {
            if (relLuminance(cardBg) < 0.6) {
              errors.push(`pump_control_fbd: Light .hmi-bezel-card background not light (${cardSt.backgroundColor}) in ${mode.name}`);
            }
            if (relLuminance(cardFg) > 0.35) {
              errors.push(`pump_control_fbd: Light .hmi-bezel-card text not dark (${cardSt.color}) in ${mode.name}`);
            }
          } else {
            if (relLuminance(cardBg) > 0.15) {
              errors.push(`pump_control_fbd: Dark .hmi-bezel-card background not dark (${cardSt.backgroundColor}) in ${mode.name}`);
            }
            if (relLuminance(cardFg) < 0.45) {
              errors.push(`pump_control_fbd: Dark .hmi-bezel-card text not light (${cardSt.color}) in ${mode.name}`);
            }
          }
        }
        if (parseFloat(cardSt.borderTopWidth) < 1 || cardSt.borderTopStyle === "none" || !cardBorder) {
          errors.push(`pump_control_fbd: .hmi-bezel-card border missing in ${mode.name}`);
        }
        const pills = Array.from(bezel.querySelectorAll(".hmi-pill"));
        const lightBtns = Array.from(bezel.querySelectorAll(".hmi-light-btn"));
        if (pills.length === 0) {
          errors.push("pump_control_fbd: no .hmi-pill elements in HMI bezel");
        }
        if (lightBtns.length === 0) {
          errors.push("pump_control_fbd: no .hmi-light-btn backlight pills in HMI bezel");
        }
        for (const pill of pills) {
          const st = getComputedStyle(pill);
          const fg = rgbParts(st.color);
          const bg = rgbParts(st.backgroundColor);
          const bc = rgbParts(st.borderTopColor);
          const label = (pill.textContent || "").trim().slice(0, 28);
          if (!fg || !bg) {
            errors.push(`pump_control_fbd: cannot parse HMI pill colors for '${label}'`);
            continue;
          }
          const ratio = contrastRatio(fg, bg);
          if (ratio < 4.5) {
            errors.push(
              `pump_control_fbd: HMI pill '${label}' contrast ${ratio.toFixed(2)} < 4.5 ` +
              `(${st.color} on ${st.backgroundColor}) in ${mode.name}`
            );
          }
          if (isLight && relLuminance(bg) < 0.6) {
            errors.push(`pump_control_fbd: Light HMI pill '${label}' background not light (${st.backgroundColor}) in ${mode.name}`);
          }
          if (!isLight && relLuminance(bg) > 0.15) {
            errors.push(`pump_control_fbd: Dark HMI pill '${label}' background not dark (${st.backgroundColor}) in ${mode.name}`);
          }
          if (pill.classList.contains("hmi-light-btn")) {
            if (parseFloat(st.borderTopWidth) < 1 || st.borderTopStyle === "none" || !bc) {
              errors.push(`pump_control_fbd: HMI backlight pill '${label}' border not visible in ${mode.name}`);
            }
          }
        }
        for (const control of Array.from(bezel.querySelectorAll(".hmi-device, .hmi-screen"))) {
          const st = getComputedStyle(control);
          const fg = rgbParts(st.color);
          const bg = rgbParts(st.backgroundColor);
          const label = (control.textContent || control.getAttribute("aria-label") || control.tagName).trim().slice(0, 28);
          if (!fg || !bg) {
            errors.push(`pump_control_fbd: cannot parse HMI control colors for '${label}'`);
            continue;
          }
          const ratio = contrastRatio(fg, bg);
          if (ratio < 4.5) {
            errors.push(
              `pump_control_fbd: HMI control '${label}' contrast ${ratio.toFixed(2)} < 4.5 ` +
              `(${st.color} on ${st.backgroundColor}) in ${mode.name}`
            );
          }
          if (!control.classList.contains("hmi-active")) {
            if (isLight && relLuminance(bg) < 0.6) {
              errors.push(`pump_control_fbd: Light HMI control '${label}' background not light (${st.backgroundColor}) in ${mode.name}`);
            }
            if (!isLight && relLuminance(bg) > 0.15) {
              errors.push(`pump_control_fbd: Dark HMI control '${label}' background not dark (${st.backgroundColor}) in ${mode.name}`);
            }
          }
        }
        for (const muted of Array.from(bezel.querySelectorAll(".hmi-family, .hmi-geometry"))) {
          if (!cardBg) continue;
          const st = getComputedStyle(muted);
          const fg = rgbParts(st.color);
          const label = (muted.textContent || "").trim().slice(0, 28);
          if (!fg || contrastRatio(fg, cardBg) < 4.5) {
            errors.push(`pump_control_fbd: muted HMI label '${label}' contrast below 4.5 in ${mode.name}`);
          }
        }
        const fallback = bezel.querySelector(".hmi-fallback");
        if (fallback && cardBg) {
          const fst = getComputedStyle(fallback);
          const ffg = rgbParts(fst.color);
          if (!ffg || contrastRatio(ffg, cardBg) < 4.5) {
            errors.push(`pump_control_fbd: HMI fallback text contrast below 4.5 in ${mode.name}`);
          }
        }
        const lcdWrap = bezel.querySelector(".hmi-lcd-wrap");
        const lcdScreen = bezel.querySelector(".hmi-lcd[data-hmi-bm]") || bezel.querySelector(".hmi-lcd");
        if (!lcdWrap || !lcdScreen) {
          errors.push("pump_control_fbd: missing inner physical LCD bezel/screen");
        } else {
          const wrapSt = getComputedStyle(lcdWrap);
          const wrapBg = rgbParts(wrapSt.backgroundColor);
          const wrapBorder = rgbParts(wrapSt.borderTopColor);
          if (!wrapBg || relLuminance(wrapBg) > 0.05) {
            errors.push(`pump_control_fbd: inner physical LCD bezel must stay dark in ${mode.name} (${wrapSt.backgroundColor})`);
          }
          if (!wrapBorder || relLuminance(wrapBorder) > 0.05) {
            errors.push(`pump_control_fbd: inner physical LCD bezel border must stay dark in ${mode.name} (${wrapSt.borderTopColor})`);
          }
          const lcdSt = getComputedStyle(lcdScreen);
          const lfg = rgbParts(lcdSt.color);
          const lbg = rgbParts(lcdSt.backgroundColor);
          if (!lfg || !lbg) {
            errors.push(`pump_control_fbd: cannot parse inner LCD screen colors in ${mode.name}`);
          } else {
            const lcdRatio = contrastRatio(lfg, lbg);
            if (lcdRatio < 4.5) {
              errors.push(
                `pump_control_fbd: inner LCD text contrast ${lcdRatio.toFixed(2)} < 4.5 ` +
                `(${lcdSt.color} on ${lcdSt.backgroundColor}) in ${mode.name}`
              );
            }
            if (relLuminance(lbg) < 0.5) {
              errors.push(`pump_control_fbd: inner LCD screen tint not light in ${mode.name} (${lcdSt.backgroundColor})`);
            }
          }
        }
      }
    }
    if (demoId === "pump_control_fbd" && mode.name === "Light") {
      const altBtn = idoc.querySelector('[data-toggle-view="alt"]');
      const nativeBtn = idoc.querySelector('[data-toggle-view="native"]');
      if (!altBtn || !nativeBtn) {
        errors.push("FBD/LAD toggle missing on pump_control_fbd");
      } else if (altBtn.disabled) {
        errors.push("FBD/LAD toggle should be enabled on pump_control_fbd");
      } else {
        altBtn.click();
        const card = altBtn.closest(".card");
        const altSvg = card && card.querySelector(".svg-view-alt svg");
        if (!card || !card.classList.contains("show-alt") || !altSvg) {
          errors.push("FBD/LAD toggle failed to switch to IEC LAD networks");
        } else if (!(altSvg.textContent || "").includes("Network 1:")) {
          errors.push("IEC LAD networks missing 'Network 1:' banner on pump_control_fbd");
        }
        nativeBtn.click();
      }
      const stBtn = idoc.querySelector('[data-toggle-view="st"]');
      if (!stBtn) {
        errors.push("ST toggle missing on pump_control_fbd");
      } else if (nativeBtn) {
        stBtn.click();
        const stCard = stBtn.closest(".card");
        const stWrap = stCard && stCard.querySelector(".svg-view-st");
        const stCode = stWrap && stWrap.querySelector("pre.code-well code");
        const copyStBtn = stWrap && stWrap.querySelector("[data-copy-st]");
        if (!stCard || !stCard.classList.contains("show-st") || !stCode) {
          errors.push("ST toggle failed to switch to ST code well");
        } else {
          const stText = stCode.textContent || "";
          if (!stText.includes("PROGRAM PumpControlMain")) {
            errors.push("ST code well missing PumpControlMain program");
          }
          if (getComputedStyle(stWrap).display === "none") {
            errors.push("ST code well hidden when ST view is active");
          }
        }
        if (!copyStBtn || (copyStBtn.textContent || "").trim() !== "Copy ST") {
          errors.push("Copy ST button missing in ST view");
        }
        nativeBtn.click();
      }
      const wrapEl = idoc.querySelector(".svg-view-native");
      const svgEl = wrapEl && wrapEl.querySelector("svg");
      if (svgEl && wrapEl && svgEl.getBoundingClientRect().width > wrapEl.clientWidth + 2) {
        errors.push("SVG overflows the viewer pane in Fit mode");
      }
    }
    if (demoId === "protected_v84_oa004" && idoc.querySelector('[data-toggle-view="alt"]')) {
      errors.push("FBD/LAD toggle should not appear on OA004 metadata-only view");
    }
    const sfcSvgs = Array.from(idoc.querySelectorAll("svg.sfc-svg"));
    if (sfcSvgs.length > 0 && (mode.lang === "en" || mode.lang === "es")) {
      sfcSvgs.forEach((svg, sIdx) => {
        const card = svg.closest(".card");
        const prevClasses = card ? card.className : "";
        if (card) card.classList.add("show-sfc");
        try {
          const titleEl = svg.querySelector(".sfc-title");
          const titleTxt = titleEl ? (titleEl.textContent || "").trim() : "";
          if (titleTxt.includes("SFC (Inferred) / SFC (Inferido)")) {
            errors.push(`sfc[${sIdx}] mixed-language title in ${mode.lang}: ${titleTxt}`);
          }
          // Skip getBBox() when an ancestor tab/pane is hidden (e.g. Classic pane in Compact mode)
          const svgBounds = svg.getBoundingClientRect();
          if (svgBounds.width <= 0 || svgBounds.height <= 0) {
            return;
          }
          svg.querySelectorAll(".sfc-step").forEach((txtEl) => {
            let rectEl = txtEl.previousElementSibling;
            while (rectEl && rectEl.tagName.toLowerCase() !== "rect") {
              rectEl = rectEl.previousElementSibling;
            }
            if (!rectEl) {
              errors.push(`sfc[${sIdx}] step text missing enclosing rect: ${txtEl.textContent}`);
              return;
            }
            const tb = txtEl.getBBox();
            const rb = rectEl.getBBox();
            if (tb.x < rb.x + 4 || tb.x + tb.width > rb.x + rb.width - 4) {
              errors.push(
                `sfc[${sIdx}] step overflow (${mode.lang}): "${txtEl.textContent}" text=[${tb.x.toFixed(1)},${(tb.x + tb.width).toFixed(1)}] innerRect=[${rb.x.toFixed(1)},${(rb.x + rb.width).toFixed(1)}]`
              );
            }
          });
        } finally {
          if (card) card.className = prevClasses;
        }
      });
    }
  }

  return { ok: errors.length === 0, errors };
})()
"""

_SIM_CHECK_SCRIPT = """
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
    if (stText.includes("I1 : Q1") || /\\bI1\\s*\\(\\s*\\)\\s*;/.test(stText)) {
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
    await wait(30);
    if (!q1Pill.classList.contains("on") || !q2Pill.classList.contains("on")) {
      errors.push("motor_starter_kop: seal-in latch failed after releasing I1");
    }
    const altBtn = idoc.querySelector('[data-toggle-view="alt"]');
    if (altBtn) altBtn.click();
    const q1Blk = idoc.querySelector('[data-sim-block="Q1"]');
    if (!q1Blk || !q1Blk.classList.contains("sim-blk-on")) {
      errors.push("motor_starter_kop: expected Q1 FBD block highlighted (.sim-blk-on) while latched");
    }

    // Live mode toggles during Simulate must preserve latched state and continue running
    btnRun.click();
    await wait(80);
    const liveToggles = [
      ["btn-layout-compact", "Compact"],
      ["btn-layout-classic", "Classic"],
      ["btn-theme", "Dark"],
      ["btn-theme", "Light"],
      ["btn-lang-es", "ES"],
      ["btn-lang-en", "EN"],
    ];
    for (const [btnId, label] of liveToggles) {
      const toggleBtn = document.getElementById(btnId);
      if (!toggleBtn) {
        errors.push(`motor_starter_kop: missing ${btnId} for live ${label} toggle`);
        continue;
      }
      toggleBtn.click();
      await wait(80);
      if (simPanel.hidden || btnSim.getAttribute("aria-pressed") !== "true") {
        errors.push(`motor_starter_kop: Simulate closed during live ${label} toggle`);
      }
      if (!q1Pill.classList.contains("on") || !(q1Pill.textContent || "").includes("Q1: 1")) {
        errors.push(`motor_starter_kop: Q1 state lost during live ${label} toggle (${q1Pill.textContent})`);
      }
      checkOverflow(`motor_starter_kop live ${label}`);
    }
    btnRun.click();
    await wait(30);

    // Stop (I2 ON) -> Step: Q1 & Q2 drop OFF
    i2Btn.click();
    btnStep.click();
    await wait(30);
    if (q1Pill.classList.contains("on") || q2Pill.classList.contains("on")) {
      errors.push("motor_starter_kop: Stop (I2) failed to drop Q1/Q2");
    }
    // Release Stop, trip Overload (I3 ON) -> Step: Q3 FaultLamp turns ON
    i2Btn.click();
    i3Btn.click();
    btnStep.click();
    await wait(30);
    if (!q3Pill.classList.contains("on") || q1Pill.classList.contains("on")) {
      errors.push("motor_starter_kop: Overload (I3) failed to turn Q3 FaultLamp ON");
    }
    i3Btn.click();

    // Run continuous 50 ms scans, then pause
    btnRun.click();
    await wait(180);
    btnRun.click();
    const scansAfterRun = Number(scanEl.textContent);
    if (!(scansAfterRun >= 6)) {
      errors.push(`motor_starter_kop: expected >=6 scans after Run, got ${scansAfterRun}`);
    }

    // Reset clears scanCount, I1-I3, Q1-Q3, and SVG highlight
    btnReset.click();
    await wait(30);
    if (scanEl.textContent !== "0" || q1Pill.classList.contains("on") || q2Pill.classList.contains("on") || q3Pill.classList.contains("on") || q1Blk.classList.contains("sim-blk-on")) {
      errors.push("motor_starter_kop: Reset failed to clear scanCount/Q1-Q3/highlight");
    }

    // Leave running and switch demos to verify zero leaked timers
    btnRun.click();
    await wait(70);
  }

  // 2. pump_control_fbd: switching demo must cleanly stop & close previous simulation
  idoc = await selectDemo("pump_control_fbd");
  if (!simPanel.hidden || btnSim.getAttribute("aria-pressed") !== "false") {
    errors.push("pump_control_fbd: switching demo did not close/reset Simulate panel");
  }
  await wait(120);
  if (scanEl.textContent !== "0") {
    errors.push(`pump_control_fbd: leaked timer after demo switch (scan=${scanEl.textContent})`);
  }
  await checkExports("pump_control_fbd");

  const pumpHmiScreen = idoc.querySelector(".hmi-screen");
  const pumpHmiScreenBeforeValue = pumpHmiScreen ? pumpHmiScreen.value : null;
  const pumpHmiScreenBeforeText = pumpHmiScreen ? (pumpHmiScreen.textContent || "") : null;
  if (!pumpHmiScreen) {
    errors.push("pump_control_fbd: missing .hmi-screen before activating Simulate");
  }

  // Toggle Simulate ON on pump_control_fbd
  btnSim.click();
  await wait(60);
  const pumpPicker = document.getElementById("sim-diagram-picker");
  if (!pumpPicker || pumpPicker.hidden !== true) {
    errors.push("pump_control_fbd: single-diagram #sim-diagram-picker must stay hidden");
  }
  checkOverflow("pump_control_fbd sim Light");

  const b001Ovr = document.querySelector('button[data-sim-override="B001"]');
  const b003Ovr = document.querySelector('button[data-sim-override="B003"]');
  const b004Num = document.querySelector('input[data-sim-override-num="B004"]');
  const m25Btn = document.querySelector('[data-sim-input="M25"]');
  const m28Btn = document.querySelector('[data-sim-input="M28"]');
  const simLcd = document.getElementById("sim-lcd-screen");
  const simBl = document.getElementById("sim-lcd-backlight");

  if (!b001Ovr || !b003Ovr || !b004Num || !m25Btn || !m28Btn || !simLcd || !simBl) {
    errors.push("pump_control_fbd: missing expected override/marker/LCD controls");
  } else {
    b001Ovr.click();
    b003Ovr.click();
    b004Num.value = "42";
    b004Num.dispatchEvent(new Event("input", { bubbles: true }));
    m28Btn.click();
    btnStep.click();
    await wait(40);

    const fbdB001 = idoc.querySelector('svg.fbd-svg [data-sim-block="B001"]');
    const fbdB005 = idoc.querySelector('svg.fbd-svg [data-sim-block="B005"]');
    const wireB001 = idoc.querySelector('svg.fbd-svg [data-sim-wire-src="B001"]');
    const ladNoB001 = idoc.querySelector('svg.lad-svg [data-sim-lad-contact="B001"][data-sim-lad-neg="0"]');
    if (!fbdB001?.classList.contains("sim-blk-on") || !fbdB005?.classList.contains("sim-blk-on")) {
      errors.push("pump_control_fbd: expected B001 and B005 FBD blocks highlighted");
    }
    if (!wireB001?.classList.contains("sim-wire-on")) {
      errors.push("pump_control_fbd: expected B001 outgoing FBD wire highlighted");
    }
    if (!ladNoB001?.classList.contains("sim-lad-on")) {
      errors.push("pump_control_fbd: expected B001 LAD contact highlighted");
    }
    if (!(simLcd.textContent || "").includes("PUMP STATION 01") || !(simLcd.textContent || "").includes("FLOW: 42 L/m")) {
      errors.push(`pump_control_fbd: mini LCD missing interpolated text: '${simLcd.textContent}'`);
    }
    if (simBl.textContent !== "AMBER") {
      errors.push(`pump_control_fbd: expected AMBER backlight, got '${simBl.textContent}'`);
    }
    checkSimLcd("pump_control_fbd sim Light", "light");

    // Verify inner dossier LOGO! LCD Preview (.hmi-bezel-card) updated live as well
    const innerBm = idoc.querySelector(".hmi-bezel-card [data-hmi-bm]");
    const innerWrap = idoc.querySelector(".hmi-bezel-card .hmi-lcd-wrap");
    if (!innerBm || !(innerBm.textContent || "").includes("FLOW: 42 L/m")) {
      errors.push("pump_control_fbd: inner dossier .hmi-bezel-card LCD text did not update live");
    }
    if (!innerWrap || innerWrap.style.getPropertyValue("--hmi-tint").trim() !== "#fde68a") {
      errors.push(`pump_control_fbd: inner dossier LCD tint expected #fde68a, got '${innerWrap?.style.getPropertyValue("--hmi-tint")}'`);
    }
    const activeAmber = idoc.querySelector(".hmi-bezel-card .hmi-light-btn.hmi-active");
    if (!activeAmber || !(activeAmber.textContent || "").includes("M28")) {
      errors.push("pump_control_fbd: active M28 backlight pill highlight missing in Simulate mode");
    } else {
      const ast = getComputedStyle(activeAmber);
      const afg = rgbParts(ast.color);
      const abg = rgbParts(ast.backgroundColor);
      if (!afg || !abg || contrastRatio(afg, abg) < 4.5) {
        errors.push(`pump_control_fbd: active M28 backlight pill contrast too low (${ast.color} on ${ast.backgroundColor})`);
      }
      const inactive = idoc.querySelector(".hmi-bezel-card .hmi-light-btn:not(.hmi-active)");
      if (inactive && getComputedStyle(inactive).backgroundColor === ast.backgroundColor) {
        errors.push("pump_control_fbd: active M28 backlight pill background not distinct from inactive pills");
      }
      if (parseFloat(ast.outlineWidth) < 2 || ast.outlineStyle === "none") {
        errors.push("pump_control_fbd: active M28 backlight pill highlight outline missing");
      }
    }

    // Switch M28 OFF and M25 ON -> WHITE (#f1f5f9)
    m28Btn.click();
    m25Btn.click();
    btnStep.click();
    await wait(30);
    if (simBl.textContent !== "WHITE" || innerWrap.style.getPropertyValue("--hmi-tint").trim() !== "#f1f5f9") {
      errors.push("pump_control_fbd: M25 white backlight transition failed");
    }
    const activeWhite = idoc.querySelector(".hmi-bezel-card .hmi-light-btn.hmi-active");
    if (!activeWhite || !(activeWhite.textContent || "").includes("M25")) {
      errors.push("pump_control_fbd: active M25 backlight pill highlight missing in Simulate mode");
    } else {
      const wst = getComputedStyle(activeWhite);
      if (parseFloat(wst.outlineWidth) < 2 || wst.outlineStyle === "none") {
        errors.push("pump_control_fbd: active M25 backlight pill highlight outline missing");
      }
    }

    // Check Dark + ES + Compact overflow while Simulate panel is active
    document.getElementById("btn-theme").click();
    document.getElementById("btn-lang-es").click();
    document.getElementById("btn-layout-compact").click();
    await wait(80);
    checkSimLcd("pump_control_fbd sim Dark", "dark");
    checkOverflow("pump_control_fbd sim Dark+ES+Compact");
    document.getElementById("btn-theme").click();
    document.getElementById("btn-lang-en").click();
    document.getElementById("btn-layout-classic").click();
    await wait(80);

    // Turning Simulate OFF clears highlights and hides panel
    btnSim.click();
    await wait(40);
    if (!simPanel.hidden || idoc.querySelector(".sim-blk-on") || idoc.querySelector(".sim-wire-on")) {
      errors.push("pump_control_fbd: turning Simulate OFF did not strip SVG highlights");
    }
    const pumpHmiScreenAfter = idoc.querySelector(".hmi-screen");
    if (!pumpHmiScreenAfter ||
        pumpHmiScreenAfter.value !== pumpHmiScreenBeforeValue ||
        (pumpHmiScreenAfter.textContent || "") !== pumpHmiScreenBeforeText) {
      errors.push("pump_control_fbd: .hmi-screen did not restore pre-sim content after Simulate teardown");
    }
  }

  // 3. plant_network_project: unsupported NI/NQ manual override drives downstream AND
  idoc = await selectDemo("plant_network_project");
  btnSim.click();
  await wait(60);
  checkOverflow("plant_network_project sim open");
  const niOvr = document.querySelector('button[data-sim-override="B001"]');
  if (!niOvr) {
    errors.push("plant_network_project: missing B001 (NI) manual override");
  } else {
    niOvr.click();
    btnStep.click();
    await wait(40);
    const b2 = idoc.querySelector('svg.fbd-svg [data-sim-block="B002"]');
    const w1 = idoc.querySelector('svg.fbd-svg [data-sim-wire-src="B001"]');
    if (!b2?.classList.contains("sim-blk-on") || !w1?.classList.contains("sim-wire-on")) {
      errors.push("plant_network_project: B001 override failed to highlight B002 and wire");
    }
  }
  btnSim.click();
  await wait(40);

  return { ok: errors.length === 0, errors };
})()
"""


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def _start_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(WEB_DIR))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _find_chrome() -> str:
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError("No Chrome/Chromium executable found on PATH")


class _CdpClient:
    """Minimal pure-stdlib RFC 6455 WebSocket client for Chrome DevTools Protocol."""

    def __init__(self, ws_url: str) -> None:
        without = ws_url.removeprefix("ws://")
        host_port, path = without.split("/", 1)
        host, port_s = host_port.split(":")
        self._sock = socket.create_connection((host, int(port_s)), timeout=15)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET /{path} HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self._sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise RuntimeError("CDP WebSocket handshake closed")
            buf += chunk
        self._extra = buf.split(b"\r\n\r\n", 1)[1]
        self._next_id = 1
        self.events: list[dict[str, Any]] = []

    def _recv_exact(self, n: int) -> bytes:
        while len(self._extra) < n:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise RuntimeError("CDP WebSocket closed unexpectedly")
            self._extra += chunk
        out, self._extra = self._extra[:n], self._extra[n:]
        return out

    def _read_msg(self) -> dict[str, Any]:
        while True:
            b0, b1 = self._recv_exact(2)
            opcode = b0 & 0x0F
            length = b1 & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._recv_exact(8))[0]
            payload = self._recv_exact(length)
            if opcode == 0x8:
                raise RuntimeError("CDP WebSocket closed by browser")
            if opcode in (0x1, 0x2):
                return json.loads(payload.decode("utf-8"))

    def _send_json(self, obj: dict[str, Any]) -> None:
        raw = json.dumps(obj).encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(raw)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack(">H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack(">Q", n))
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(raw))
        self._sock.sendall(bytes(header) + mask + masked)

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        cid = self._next_id
        self._next_id += 1
        self._send_json({"id": cid, "method": method, "params": params or {}})
        while True:
            msg = self._read_msg()
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error for {method}: {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def close(self) -> None:
        self._sock.close()


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def main() -> int:
    manifest = json.loads((WEB_DIR / "demos" / "manifest.json").read_text(encoding="utf-8"))
    demos = [d["id"] for d in manifest["demos"]]

    server, http_port = _start_server()
    debug_port = _free_port()
    chrome = _find_chrome()
    url = f"http://127.0.0.1:{http_port}/index.html"

    proc = subprocess.Popen(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--window-size={VIEWPORT_W},{VIEWPORT_H}",
            f"--remote-debugging-port={debug_port}",
            url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        targets = None
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json", timeout=2) as r:
                    targets = json.loads(r.read().decode("utf-8"))
                page = next((t for t in targets if t.get("type") == "page"), None)
                if page and page.get("webSocketDebuggerUrl"):
                    break
            except (OSError, ValueError):
                time.sleep(0.15)
        else:
            raise RuntimeError("Timed out waiting for Chrome DevTools target")

        cdp = _CdpClient(page["webSocketDebuggerUrl"])
        try:
            cdp.call("Runtime.enable")
            cdp.call("Log.enable")
            cdp.call("Page.enable")
            cdp.call(
                "Emulation.setDeviceMetricsOverride",
                {
                    "width": VIEWPORT_W,
                    "height": VIEWPORT_H,
                    "deviceScaleFactor": 1,
                    "mobile": False,
                },
            )
            cdp.call("Page.navigate", {"url": url})
            time.sleep(0.8)

            passed = 0
            failed = 0
            print(f"{'Demo':24s} {'Mode':8s} {'Status':6s} Details")
            print("-" * 72)
            for demo_id in demos:
                for mode in MODES:
                    expr = _CHECK_SCRIPT.replace("__MODE_JSON__", json.dumps(mode)).replace(
                        "__DEMO_ID_JSON__", json.dumps(demo_id)
                    )
                    res = cdp.call(
                        "Runtime.evaluate",
                        {"expression": expr, "awaitPromise": True, "returnByValue": True},
                    )
                    val = res.get("result", {}).get("value", {})
                    ok = bool(val.get("ok"))
                    errs = val.get("errors", [])
                    if ok:
                        passed += 1
                        print(f"{demo_id:24s} {mode['name']:8s} PASS   -")
                    else:
                        failed += 1
                        print(f"{demo_id:24s} {mode['name']:8s} FAIL   {'; '.join(errs)}")

            # Interactive Simulate mode verification across built-in demos
            sim_res = cdp.call(
                "Runtime.evaluate",
                {"expression": _SIM_CHECK_SCRIPT, "awaitPromise": True, "returnByValue": True},
            )
            sim_val = sim_res.get("result", {}).get("value", {})
            if sim_val.get("ok"):
                passed += 1
                print(f"{'simulate_interactive':24s} {'3-demos':8s} PASS   -")
            else:
                failed += 1
                print(
                    f"{'simulate_interactive':24s} {'3-demos':8s} FAIL   "
                    f"{'; '.join(sim_val.get('errors', ['unknown']))}"
                )

            # Verify localStorage persistence across reload (Dark + ES + Compact)
            cdp.call(
                "Runtime.evaluate",
                {
                    "expression": (
                        'document.getElementById("btn-theme").click();'
                        'document.getElementById("btn-lang-es").click();'
                        'document.getElementById("btn-layout-compact").click();'
                    ),
                    "returnByValue": True,
                },
            )
            cdp.call("Page.reload", {})
            time.sleep(0.8)
            persist_res = cdp.call(
                "Runtime.evaluate",
                {
                    "expression": (
                        '({theme: document.documentElement.getAttribute("data-theme"), '
                        'lang: document.documentElement.lang, '
                        'layout: document.documentElement.getAttribute("data-layout")})'
                    ),
                    "returnByValue": True,
                },
            )
            pv = persist_res.get("result", {}).get("value", {})
            if pv.get("theme") != "dark" or pv.get("lang") != "es" or pv.get("layout") != "compact":
                print(f"localStorage persistence FAIL: {pv}")
                failed += 1
            else:
                print(f"localStorage persistence PASS: {pv}")

            # Check console/page errors collected across the session
            js_errs = [
                e for e in cdp.events if e.get("method") == "Runtime.exceptionThrown"
            ]
            console_errs = [
                e
                for e in cdp.events
                if (
                    e.get("method") == "Runtime.consoleAPICalled"
                    and e.get("params", {}).get("type") == "error"
                )
                or (
                    e.get("method") == "Log.entryAdded"
                    and e.get("params", {}).get("entry", {}).get("level") == "error"
                )
            ]
            if js_errs:
                print(f"JS exceptions: {len(js_errs)}")
                failed += len(js_errs)
            if console_errs:
                print(f"Console/Log errors: {len(console_errs)} -> {console_errs[:2]}")
                failed += len(console_errs)

            print(f"\nvisual_verify: {passed}/{passed + failed} passed")
            return 0 if failed == 0 else 1
        finally:
            cdp.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        server.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
