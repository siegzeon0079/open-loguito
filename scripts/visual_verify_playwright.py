"""Playwright end-to-end gate for the offline Pages shell at 1280x800."""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright
from visual_verify_browser import _start_server

REPO_ROOT = Path(__file__).resolve().parent.parent
VERIFY_DIR = Path(
    os.environ.get(
        "LOGUITO_VERIFY_DIR",
        str(Path(tempfile.gettempdir()) / "loguito_verify"),
    )
)
SAMPLES_DIR = REPO_ROOT / "Samples"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


async def run() -> int:
    VERIFY_DIR.mkdir(parents=True, exist_ok=True)
    downloads_dir = VERIFY_DIR / "downloads"
    downloads_dir.mkdir(parents=True, exist_ok=True)
    server, port = _start_server()
    chrome_bin = shutil.which("google-chrome-stable")
    if not chrome_bin:
        raise RuntimeError("google-chrome-stable is required for the Playwright gate")
    counters = {
        "console_errors": 0,
        "pageerrors": 0,
        "csp_violations": 0,
        "failed_requests": 0,
        "4xx_5xx_responses": 0,
    }

    def on_console(message: object) -> None:
        if getattr(message, "type", "") == "error":
            counters["console_errors"] += 1

    def on_response(response: object) -> None:
        if getattr(response, "status", 0) >= 400:
            counters["4xx_5xx_responses"] += 1

    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                executable_path=chrome_bin,
                headless=True,
                downloads_path=str(downloads_dir),
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                accept_downloads=True,
            )
            await context.add_init_script(
                """(() => {
                    window.__verifyCspViolations = 0;
                    document.addEventListener("securitypolicyviolation", () => {
                        try {
                            window.top.__verifyCspViolations =
                                (window.top.__verifyCspViolations || 0) + 1;
                        } catch {
                            window.__verifyCspViolations += 1;
                        }
                    });
                })();"""
            )
            page = await context.new_page()
            page.on("console", on_console)
            page.on("pageerror", lambda _: counters.__setitem__("pageerrors", counters["pageerrors"] + 1))
            page.on(
                "requestfailed",
                lambda _: counters.__setitem__("failed_requests", counters["failed_requests"] + 1),
            )
            page.on("response", on_response)
            url = f"http://127.0.0.1:{port}/index.html"
            await page.goto(url, wait_until="domcontentloaded")
            viewer = page.frame_locator("#viewer")
            await viewer.locator("svg").first.wait_for(state="visible", timeout=45_000)
            await page.screenshot(path=str(VERIFY_DIR / "demo_light.png"), full_page=True)

            tab_buttons = viewer.locator(".tab-btn")
            tab_count = await tab_buttons.count()
            require(tab_count >= 6, f"Expected viewer tabs, found {tab_count}")
            for index in range(tab_count):
                button = tab_buttons.nth(index)
                tab_id = await button.get_attribute("data-tab")
                require(bool(tab_id), f"Viewer tab {index} has no data-tab")
                await button.click()
                require("active" in (await button.get_attribute("class") or ""), f"Tab did not activate: {tab_id}")
                require(await viewer.locator(f"#{tab_id}").is_visible(), f"Tab panel is not visible: {tab_id}")
            print(f"A tabs: {tab_count}/{tab_count} working")

            old_viewer_src = await page.locator("#viewer").get_attribute("src")
            await page.locator("#demo-select").select_option(value="motor_starter_kop")
            await page.wait_for_function(
                "(previous) => document.querySelector('#viewer').src !== previous",
                arg=old_viewer_src,
                timeout=20_000,
            )
            await viewer.locator("svg").first.wait_for(state="visible", timeout=20_000)
            require(
                await page.locator("#demo-select").input_value() == "motor_starter_kop",
                "Second demo selection did not persist",
            )
            print("A second demo: motor_starter_kop loaded")

            await page.locator("#btn-sim-toggle").click()
            await page.locator("#sim-panel").wait_for(state="visible")
            await page.locator("#btn-sim-step").click()
            require(await page.locator("#sim-scan-count").inner_text() == "1", "Step did not advance one scan")
            i1 = page.locator('#sim-body [data-sim-input="I1"]')
            require(await i1.is_visible(), "I1 simulator input is missing")
            await i1.click()
            require("I1: 1" in await i1.inner_text(), "I1 force did not update its displayed state")
            await page.locator("#btn-sim-step").click()
            before_run = int(await page.locator("#sim-scan-count").inner_text())
            await page.locator("#btn-sim-run").click()
            await page.wait_for_function(
                "(previous) => Number(document.querySelector('#sim-scan-count').textContent) > previous",
                arg=before_run,
                timeout=3_000,
            )
            await page.screenshot(path=str(VERIFY_DIR / "sim_active.png"), full_page=True)
            await page.locator("#btn-sim-run").click()
            require(await page.locator("#sim-state-badge").inner_text() == "PAUSED", "Simulator did not pause")
            await page.locator("#btn-sim-reset").click()
            require(await page.locator("#sim-scan-count").inner_text() == "0", "Simulator did not reset")

            await page.locator("#btn-sim-toggle").click()
            await page.locator("#demo-select").select_option(value="pump_control_fbd")
            await page.wait_for_timeout(500)
            await page.locator("#btn-sim-toggle").click()
            await page.locator("#sim-panel").wait_for(state="visible")
            m25 = page.locator('#sim-body [data-sim-input="M25"]')
            require(await m25.is_visible(), "Pump demo M25 backlight input is missing")
            await m25.click()
            await page.locator("#btn-sim-step").click()
            require(
                await page.locator("#sim-lcd-backlight").inner_text() in {"WHITE", "DARK-GREEN"},
                "LCD backlight did not reflect the M25 simulation state",
            )
            require(await page.locator("#sim-lcd-screen").is_visible(), "Simulator LCD preview is missing")
            print("B simulator: step, run/pause, I1, reset, and LCD/backlight passed")

            await page.locator("#btn-theme").click()
            await page.locator("#btn-layout-compact").click()
            await page.locator("#btn-lang-es").click()
            iframe_state = await viewer.locator("html").evaluate(
                "(node) => [node.dataset.theme, node.dataset.layout, node.lang]"
            )
            outer_state = await page.locator("html").evaluate(
                "(node) => [node.dataset.theme, node.dataset.layout, node.lang]"
            )
            require(outer_state == ["dark", "compact", "es"], f"Outer preferences mismatch: {outer_state}")
            require(iframe_state == outer_state, f"Viewer preferences did not sync: {iframe_state}")
            await page.locator("#btn-theme").click()
            await page.locator("#btn-layout-classic").click()
            await page.locator("#btn-lang-en").click()
            print("C shell/viewer theme, layout, and language synchronized")

            sample_files = sorted(SAMPLES_DIR.rglob("*.lsc"))
            require(bool(sample_files), "No local .lsc sample is available for upload verification")
            old_viewer_src = await page.locator("#viewer").get_attribute("src")
            await page.locator("#file-input").set_input_files(str(sample_files[0]))
            await page.wait_for_function(
                "(previous) => document.querySelector('#viewer').src !== previous",
                arg=old_viewer_src,
                timeout=120_000,
            )
            await viewer.locator("svg").first.wait_for(state="visible", timeout=120_000)
            await page.wait_for_function(
                "() => document.querySelector('#file-input').value === ''",
                timeout=10_000,
            )
            require(await page.locator("#export-select").is_enabled(), "Export remained disabled after upload")
            async with page.expect_download(timeout=20_000) as download_info:
                await page.locator("#export-select").select_option(value="html")
            download = await download_info.value
            export_path = downloads_dir / "uploaded_dossier.html"
            await download.save_as(str(export_path))
            require(export_path.stat().st_size > 0, "Uploaded dossier export was empty")
            require(await page.locator("#export-select").input_value() == "", "Export select did not reset")
            print("D local .lsc upload, SVG render, input reset, and HTML export passed")

            await page.locator("#btn-theme").click()
            await page.locator("#btn-layout-compact").click()
            await page.locator("#btn-lang-es").click()
            local_dark_state = await viewer.locator("html").evaluate(
                "(node) => [node.dataset.theme, node.dataset.layout, node.lang]"
            )
            require(local_dark_state == ["dark", "compact", "es"], f"Uploaded viewer state mismatch: {local_dark_state}")
            await page.screenshot(path=str(VERIFY_DIR / "local_dark_es.png"), full_page=True)
            await page.locator("#btn-theme").click()
            await page.locator("#btn-lang-en").click()
            await page.locator("#btn-layout-classic").click()
            local_light_state = await viewer.locator("html").evaluate(
                "(node) => [node.dataset.theme, node.dataset.layout, node.lang]"
            )
            require(local_light_state == ["light", "classic", "en"], f"Live state reset mismatch: {local_light_state}")
            await page.screenshot(path=str(VERIFY_DIR / "local_light_en.png"), full_page=True)
            print("D live Dark/Compact/ES -> Light/EN/Classic update passed")

            counters["csp_violations"] = await page.evaluate("window.__verifyCspViolations || 0")
            print("E browser-event counters: " + ", ".join(f"{key}={value}" for key, value in counters.items()))
            require(all(value == 0 for value in counters.values()), f"Browser event errors: {counters}")
            await browser.close()
            return 0
    finally:
        server.shutdown()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run()))
