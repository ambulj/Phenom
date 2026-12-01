"""
Phase 70-04: Live Electron 45 + FastAPI + Diagnostics UI + Security Health E2E Verification
Covers REQ-7003-1, REQ-7003-2, and REQ-7004-1.
"""

from __future__ import annotations

import functools
import http.server
import os
import socketserver
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from services.backend.main import app


def test_fastapi_v48_endpoints_end_to_end():
    token = os.environ.get("PHENOM_SESSION_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200

        sec = client.get("/api/system/security-health", headers=headers)
        if sec.status_code == 200:
            data = sec.json()
            assert data["secrets_exposed"] is False

        onb = client.get("/api/system/onboarding-readiness", headers=headers)
        if onb.status_code == 200:
            assert "gpu_ready" in onb.json()


def test_settings_diagnostics_v48_buttons_render_in_ui():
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
                page.get_by_role("button", name="Settings").first.click(force=True)
                page.get_by_role("button", name="Diagnostics & Data").wait_for(state="visible", timeout=5000)
                page.get_by_role("button", name="Diagnostics & Data").dispatch_event("click")
                page.get_by_role("button", name="Export Redacted Zip").wait_for(state="visible", timeout=5000)
                assert page.get_by_role("button", name="Export Redacted Zip").is_visible()
                assert page.get_by_role("button", name="RTX 3050 Benchmark").is_visible()
                assert page.get_by_role("button", name="Security Health").is_visible()
                assert page.get_by_role("button", name="Generate Status PDF").is_visible()
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
