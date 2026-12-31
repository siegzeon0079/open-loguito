DEMO_CHECK_PART_2 = r"""              `pump_control_fbd: .hmi-bezel-card text contrast ${cardRatio.toFixed(2)} < 4.5 ` +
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
