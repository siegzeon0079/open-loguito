"use strict";
  const buildDiagramIdMaps = function buildDiagramIdMaps(programData) {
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

  const getSimulatableDiagramEntries = function getSimulatableDiagramEntries(programData) {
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

  const updateSimDiagramSelector = function updateSimDiagramSelector() {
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

  const resetSimDiagramSelection = function resetSimDiagramSelection() {
    const entries = getSimulatableDiagramEntries(currentProgramData);
    selectedSimDiagramIndex = entries.length > 0 ? entries[0].index : -1;
    updateSimDiagramSelector();
  }

  const buildScopedProgramData = function buildScopedProgramData() {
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

  const selectSimDiagramByIndex = function selectSimDiagramByIndex(index) {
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
