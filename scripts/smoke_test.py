"""Smoke test for open-loguito static web shell and CLI (--local or --live)."""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import subprocess
import threading
import urllib.request
from pathlib import Path

from open_zba import __version__

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"
LIVE_URL = "https://siegzeon0079.github.io/open-loguito/"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def _fetch_status(url: str) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": f"open-loguito-smoke/{__version__}"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.status, resp.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke test for open-loguito Pages & CLI.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local", action="store_true", help="Check locally built web/ directory.")
    mode.add_argument("--live", action="store_true", help=f"Check live site ({LIVE_URL}).")
    args = parser.parse_args(argv)

    passed = 0
    failed = 0

    def check(label: str, ok: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if ok:
            passed += 1
            print(f"[PASS] {label}")
        else:
            failed += 1
            print(f"[FAIL] {label}: {detail}")

    # CLI --version check against open_zba.__version__
    cli_bin = REPO_ROOT / ".venv" / "bin" / "open-zba"
    exe = str(cli_bin) if cli_bin.is_file() else "open-zba"
    ver = subprocess.run([exe, "--version"], capture_output=True, text=True, check=False)
    check(
        "CLI --version",
        ver.returncode == 0 and __version__ in ver.stdout,
        ver.stdout + ver.stderr,
    )

    server = None
    if args.live:
        base_url = LIVE_URL.rstrip("/")
    else:
        handler = functools.partial(_QuietHandler, directory=str(WEB_DIR))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base_url = f"http://127.0.0.1:{port}"

    try:
        st, body = _fetch_status(f"{base_url}/index.html")
        check(
            "GET index.html",
            st == 200 and b"demo-select" in body and b"viewer" in body,
            f"status={st}",
        )
        check(
            f"index.html references ?v={__version__}",
            f"?v={__version__}".encode() in body,
            f"missing ?v={__version__}",
        )

        if not args.live:
            st_sim, sim_body = _fetch_status(f"{base_url}/sim_core.js")
            check(
                "GET sim_core.js",
                st_sim == 200 and b"PlcSimEngine" in sim_body and b"loadIR" in sim_body,
                f"status={st_sim}",
            )
            st_adapter, adapter_body = _fetch_status(f"{base_url}/sim_adapter_logo.js")
            check(
                "GET sim_adapter_logo.js",
                st_adapter == 200 and b"adaptLogoProgram" in adapter_body and b"loadLogoProgram" in adapter_body,
                f"status={st_adapter}",
            )
            st_panel, panel_body = _fetch_status(f"{base_url}/sim_panel.js")
            check(
                "GET sim_panel.js",
                st_panel == 200 and b"SimPanel" in panel_body and b"createSimPanel" in panel_body,
                f"status={st_panel}",
            )

        st, body = _fetch_status(f"{base_url}/demos/manifest.json")
        check("GET demos/manifest.json", st == 200, f"status={st}")
        manifest = json.loads(body.decode("utf-8"))
        demos = manifest.get("demos", [])
        check("manifest has 5 demos", len(demos) == 5, f"count={len(demos)}")
        st_pkg, pkg_body = _fetch_status(f"{base_url}/demos/open_zba.zip")
        check(
            "GET demos/open_zba.zip",
            st_pkg == 200 and pkg_body.startswith(b"PK\x03\x04"),
            f"status={st_pkg}",
        )

        for d in demos:
            html_rel = d["html"]
            st, html_body = _fetch_status(f"{base_url}/{html_rel}")
            check(f"GET {html_rel}", st == 200 and b"<!DOCTYPE html>" in html_body, f"status={st}")
            st_rel = d.get("st")
            if st_rel:
                st, st_body = _fetch_status(f"{base_url}/{st_rel}")
                check(
                    f"GET {st_rel}",
                    st == 200 and b"open-loguito IEC 61131-3 Structured Text" in st_body,
                    f"status={st}",
                )
    finally:
        if server is not None:
            server.shutdown()

    print(f"\nsmoke_test: {passed}/{passed + failed} passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
