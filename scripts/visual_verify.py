"""Pure-stdlib headless Chromium visual and simulator regression gate (1280x800)."""

from __future__ import annotations

import json
import subprocess
import time
import urllib.request
from pathlib import Path

from visual_verify_browser import _CdpClient, _find_chrome, _free_port, _start_server
from visual_verify_checks import _CHECK_SCRIPT, _SIM_CHECK_SCRIPT

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"
VIEWPORT_W = 1280
VIEWPORT_H = 800

MODES = [
    {"name": "Light", "theme": "light", "lang": "en", "layout": "classic"},
    {"name": "Dark", "theme": "dark", "lang": "en", "layout": "classic"},
    {"name": "ES", "theme": "light", "lang": "es", "layout": "classic"},
    {"name": "Classic", "theme": "light", "lang": "en", "layout": "classic"},
    {"name": "Compact", "theme": "light", "lang": "en", "layout": "compact"},
]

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
