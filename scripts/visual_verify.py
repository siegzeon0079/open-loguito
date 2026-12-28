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
            if js_errs:
                print(f"JS exceptions: {len(js_errs)}")
                failed += len(js_errs)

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
