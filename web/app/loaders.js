"use strict";
  const downloadBlob = function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const loadDemo = function loadDemo(demo) {
    if (!demo) return;
    const gen = ++loadGeneration;
    if (simPanelController) simPanelController.deactivate();
    currentProgramData = null;
    resetSimDiagramSelection();
    setStatus("");
    currentExports = {
      name: demo.id,
      urls: { html: demo.html, json: demo.json, csv: demo.csv, st: demo.st },
    };
    exportSel.disabled = false;
    exportSel.value = "";

    const htmlPromise = fetch(demo.html, { cache: "no-store" }).then((res) => res.text());
    const jsonPromise = demo.json
      ? fetch(demo.json, { cache: "no-store" }).then((res) => (res.ok ? res.json() : null)).catch(() => null)
      : Promise.resolve(null);

    Promise.all([htmlPromise, jsonPromise])
      .then(([htmlText, parsedJson]) => {
        if (gen !== loadGeneration) return;
        currentProgramData = parsedJson;
        resetSimDiagramSelection();
        setViewerHtml(htmlText);
      })
      .catch(() => {
        if (gen !== loadGeneration) return;
        viewer.src = demo.html;
      });
  }

  demoSel.addEventListener("change", () => {
    const found = demos.find((d) => d.id === demoSel.value);
    if (found) loadDemo(found);
  });

  exportSel.addEventListener("change", () => {
    const kind = exportSel.value;
    exportSel.value = "";
    if (!currentExports || !kind) return;
    const base = currentExports.name || "open_zba";
    if (currentExports.urls && currentExports.urls[kind]) {
      const url = currentExports.urls[kind];
      const a = document.createElement("a");
      a.href = url;
      a.download = url.split("/").pop() || `${base}.${kind}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      return;
    }
    if (kind === "html" && currentExports.html) {
      downloadBlob(new Blob([currentExports.html], { type: "text/html;charset=utf-8" }), `${base}_dossier.html`);
    } else if (kind === "json" && currentExports.json) {
      downloadBlob(new Blob([currentExports.json], { type: "application/json;charset=utf-8" }), `${base}.json`);
    } else if (kind === "csv" && currentExports.csv) {
      downloadBlob(new Blob([currentExports.csv], { type: "text/csv;charset=utf-8" }), `${base}_hardware.csv`);
    } else if (kind === "st" && currentExports.st) {
      downloadBlob(new Blob([currentExports.st], { type: "text/plain;charset=utf-8" }), `${base}.st`);
    }
  });

  const ensurePyodide = async function ensurePyodide() {
    if (pyodideReady) return pyodideReady;
    const t = I18N[root.lang] || I18N.en;
    setStatus(t.loadingPyodide, false);
    pyodideReady = (async () => {
      try {
        await new Promise((resolve, reject) => {
          const s = document.createElement("script");
          s.src = PYODIDE_URL;
          s.crossOrigin = "anonymous";
          s.onload = resolve;
          s.onerror = () => reject(new Error(t.errPyodideCdn));
          document.head.appendChild(s);
        });
        const py = await window.loadPyodide();
        const pkgResp = await fetch(`demos/open_zba.zip?v=${encodeURIComponent(pkgHash)}`, {
          cache: "no-store",
        });
        if (!pkgResp.ok) throw new Error(t.errFetchPkg);
        const pkgBuf = new Uint8Array(await pkgResp.arrayBuffer());
        py.FS.writeFile("/open_zba.zip", pkgBuf);
        await py.runPythonAsync(`
import sys, zipfile
with zipfile.ZipFile("/open_zba.zip", "r") as zf:
    zf.extractall("/pkg")
if "/pkg" not in sys.path:
    sys.path.insert(0, "/pkg")
`);
        return py;
      } catch (err) {
        pyodideReady = null;
        throw err;
      }
    })();
    return pyodideReady;
  }

  const handleFile = async function handleFile(file) {
    if (!file) return;
    const gen = ++loadGeneration;
    if (simPanelController) simPanelController.deactivate();
    currentProgramData = null;
    resetSimDiagramSelection();
    const t = I18N[root.lang] || I18N.en;
    let py = null;
    let inPath = null;
    try {
      py = await ensurePyodide();
      if (gen !== loadGeneration) return;
      setStatus(t.parsingFile, false);
      const buf = new Uint8Array(await file.arrayBuffer());
      const safeName = file.name.replace(/[^A-Za-z0-9_.-]+/g, "_");
      inPath = "/input/" + safeName;
      py.FS.mkdirTree("/input");
      py.FS.writeFile(inPath, buf);
      py.globals.set("INPUT_PATH", inPath);
      py.globals.set("DISPLAY_NAME", file.name);

      const resJson = await py.runPythonAsync(`
import json
from pathlib import Path
from open_zba.cli import inspect_bytes
from open_zba.fbd_to_st import export_project_st
from open_zba.render_html import build_hardware_csv, render_html_dossier

_raw = Path(INPUT_PATH).read_bytes()
_dossier = inspect_bytes(_raw, path=DISPLAY_NAME)
json.dumps({
    "name": Path(DISPLAY_NAME).stem or "open_zba",
    "html": render_html_dossier(_dossier),
    "json": json.dumps(_dossier.to_dict(), indent=2),
    "csv": build_hardware_csv(_dossier),
    "st": export_project_st(_dossier),
})
`);
      if (gen !== loadGeneration) return;
      const res = JSON.parse(resJson);
      currentExports = {
        name: res.name,
        html: res.html,
        json: res.json,
        csv: res.csv,
        st: res.st,
      };
      try {
        currentProgramData = JSON.parse(res.json);
      } catch (_) {
        currentProgramData = null;
      }
      resetSimDiagramSelection();
      demoSel.value = "";
      exportSel.disabled = false;
      exportSel.value = "";
      setStatus("");
      setViewerHtml(res.html);
    } catch (err) {
      if (gen !== loadGeneration) return;
      const detail = err && err.message ? err.message : String(err);
      setStatus(`${t.errLocalParse}: ${detail}`, true);
    } finally {
      if (py && inPath) {
        try { py.FS.unlink(inPath); } catch (_) {}
      }
    }
  }
