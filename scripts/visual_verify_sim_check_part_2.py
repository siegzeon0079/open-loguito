SIM_CHECK_PART_2 = r"""    await wait(30);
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
