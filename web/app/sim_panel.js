"use strict";
  const hasConfiguredBacklights = function hasConfiguredBacklights(engine) {
    if (!engine || !Array.isArray(engine.blocks)) return false;
    const blSet = new Set(["M8", "M25", "M26", "M27", "M28", "M29", "M30", "M31"]);
    return engine.blocks.some((b) => blSet.has(String(b.id || "").toUpperCase()));
  }

  const ensureCustomLcdGroup = function ensureCustomLcdGroup(host, t) {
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

  const handleHighlightDiagram = function handleHighlightDiagram(snapshot) {
    if (!snapshot || !simPanelController || !simPanelController.isActive()) {
      clearIframeSimVisuals();
      return;
    }
    applySimSnapshotToIframe(snapshot);
  }

  const handleCustomView = function handleCustomView(snapshot) {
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
