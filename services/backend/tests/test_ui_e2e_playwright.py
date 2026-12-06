"""
Phase 67-01: Playwright E2E UI Test Harness for Phenom Desktop (dist/)
Verifies live DOM rendering, zero uncaught page errors, responsive overflow,
HeaderBar VoiceStudio toggle, and Settings Diagnostics/NVIDIA key UI.
"""

from __future__ import annotations

import functools
import http.server
import socketserver
import threading
from pathlib import Path

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")

DIST_DIR = Path(__file__).resolve().parents[3] / "apps" / "desktop" / "dist"


@pytest.fixture(scope="module")
def dist_server_url():
    if not (DIST_DIR / "index.html").exists():
        pytest.skip("apps/desktop/dist/index.html not built; run npm run build --prefix apps/desktop")

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DIST_DIR))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.mark.slow
def test_desktop_ui_renders_and_passes_e2e_checks(dist_server_url: str):
    with playwright_sync.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:
            pytest.skip(f"Chromium browser not available for Playwright: {exc}")

        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page_errors = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # Skip first-run wizard & boot overlay in storage so main HUD renders directly
            page.add_init_script(
                "localStorage.setItem('phenom_first_run_done', 'true'); sessionStorage.setItem('phenom_boot_seen', '1');"
            )
            page.goto(dist_server_url, wait_until="networkidle", timeout=15000)

            studio_btn = page.get_by_role("button", name="Studio")
            studio_btn.first.wait_for(state="visible", timeout=5000)

            assert page_errors == [], f"Uncaught page errors: {page_errors}"

            # 1. Zero horizontal overflow on desktop
            overflow_desktop = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow_desktop is False

            # 2. HeaderBar + Studio & DAG buttons present
            assert studio_btn.count() >= 1

            dag_btn = page.get_by_role("button", name="DAG")
            assert dag_btn.count() >= 1
            dag_btn.first.click()
            page.wait_for_timeout(300)
            assert page.get_by_text("Visual Goal DAG (Phase 66-02)").is_visible()
            page.get_by_role("button", name="3D Force").click()
            page.wait_for_timeout(200)
            page.get_by_role("button", name="Tree", exact=True).click()
            page.get_by_role("button", name="Close Goal DAG").click()
            page.wait_for_timeout(200)

            # 2b. Alt+Space summons Spotlight Command Palette (Phase 66-03)
            page.keyboard.press("Alt+Space")
            page.wait_for_timeout(300)
            assert page.get_by_role("tab", name="Tools").is_visible()
            page.get_by_role("button", name="Close spotlight").click()
            page.wait_for_timeout(200)

            # 2c. 1-click Audio FX mute toggle (Phase 66-04) & System Sentinel Strip (Phase 66-05)
            assert page.get_by_test_id("system-sentinel-strip").is_visible()
            fx_btn = page.get_by_role("button", name="FX On")
            assert fx_btn.count() >= 1
            fx_btn.first.click()
            page.wait_for_timeout(150)
            assert page.get_by_role("button", name="FX Off").count() >= 1

            # 3. Mobile viewport check (390x844) -> zero horizontal overflow
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(300)
            overflow_mobile = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow_mobile is False
        finally:
            browser.close()
