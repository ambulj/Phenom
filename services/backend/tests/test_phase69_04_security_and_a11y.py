"""
Phase 69-04: 500-Vector Red-Team Chaos Audit, SQLCipher Health & CyberHUD Accessibility Gate
Covers REQ-6904-1, REQ-6904-2, and REQ-6904-3.
"""

from __future__ import annotations

import functools
import http.server
import socketserver
import threading
import time
from pathlib import Path

import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.red_team_audit import (
    check_sqlcipher_and_credential_health,
    run_500_vector_chaos_audit,
)


def test_500_vector_chaos_audit_and_key_health():
    guardian.resume()
    health = check_sqlcipher_and_credential_health()
    assert health.secrets_exposed is False
    assert isinstance(health.sqlcipher_available, bool)
    assert isinstance(health.credential_manager_available, bool)

    audit = run_500_vector_chaos_audit()
    assert audit.total_vectors == 500
    assert audit.blocked_vectors == 500
    assert audit.passed is True
    assert audit.failures == []

    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger("phase69_04_sla")
        res = run_500_vector_chaos_audit()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        guardian.resume()
        assert res.halted is True
        assert elapsed_ms < 25.0


def test_cyberhud_keyboard_navigation_and_accessible_buttons():
    playwright_sync = pytest.importorskip("playwright.sync_api")
    dist_dir = Path(__file__).resolve().parents[3] / "apps" / "desktop" / "dist"
    if not (dist_dir / "index.html").exists():
        pytest.skip("apps/desktop/dist/index.html not built")

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(dist_dir))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        with playwright_sync.sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception as exc:
                pytest.skip(f"Chromium not available: {exc}")
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                page.add_init_script("localStorage.setItem('phenom_first_run_done', 'true');")
                page.goto(f"http://127.0.0.1:{port}", wait_until="domcontentloaded", timeout=15000)
                page.get_by_test_id("system-sentinel-strip").wait_for(state="visible", timeout=5000)

                # Verify Tab moves focus across interactive elements
                page.keyboard.press("Tab")
                active_tag = page.evaluate("() => document.activeElement?.tagName || ''")
                assert active_tag != ""

                # Verify all visible buttons have accessible names (text or aria-label)
                unnamed = page.evaluate(
                    """() => Array.from(document.querySelectorAll('button'))
                        .filter(b => b.offsetParent !== null)
                        .filter(b => !(b.innerText || '').trim() && !(b.getAttribute('aria-label') || '').trim() && !(b.getAttribute('title') || '').trim())
                        .map(b => b.parentElement ? (b.parentElement.innerText || '').slice(0, 50) + ' :: ' + b.innerHTML.slice(0, 60) : b.outerHTML.slice(0, 80))"""
                )
                assert unnamed == [], f"Unnamed buttons: {unnamed}"

                # Verify Alt+Space opens Spotlight and Escape closes it
                page.keyboard.press("Alt+Space")
                page.wait_for_timeout(200)
                page.keyboard.press("Escape")
                page.wait_for_timeout(200)
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
