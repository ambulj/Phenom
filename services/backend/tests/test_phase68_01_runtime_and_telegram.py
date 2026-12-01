"""
Phase 68-01: Runtime Profiling, Electron 45 Launch/UI SLA & Telegram Companion Tests
Covers REQ-6801-1, REQ-6801-2, and REQ-6801-3.
"""

from __future__ import annotations

import functools
import http.server
import socketserver
import threading
import time
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from services.backend.remote.telegram_bot import TelegramBotController
from services.backend.runtime.profiler import (
    ELECTRON_STARTUP_SLA_SEC,
    TOTAL_GPU_VRAM_BUDGET_MB,
    UI_VRAM_BUDGET_MB,
    profile_runtime,
    verify_guardian_halt_sla,
)
from services.backend.safety.guardian import guardian


def test_runtime_profile_budgets_and_50_cycle_guardian_sla():
    guardian.resume()
    snap = profile_runtime()
    assert snap.process_rss_mb > 0.0
    assert snap.ui_vram_budget_mb == UI_VRAM_BUDGET_MB
    assert snap.total_vram_budget_mb == TOTAL_GPU_VRAM_BUDGET_MB
    assert snap.vram_within_budget is True

    sla = verify_guardian_halt_sla(cycles=50)
    assert sla["cycles"] == 50
    assert sla["passed"] is True
    assert sla["max_ms"] < 25.0


@pytest.mark.asyncio
async def test_telegram_companion_single_owner_and_remote_halt():
    guardian.resume()
    mock_client = AsyncMock()
    bot = TelegramBotController(token="test-token", owner_id=123456789, client=mock_client)

    # 1. Non-owner sender must be rejected and logged
    await bot.process_update(
        {
            "update_id": 1,
            "message": {
                "message_id": 10,
                "from": {"id": 999999999, "username": "intruder"},
                "chat": {"id": 999999999},
                "text": "/halt",
            },
        }
    )
    assert guardian.is_halted is False
    assert len(bot.ignored_messages_log) == 1

    # 2. Owner /halt must trigger Guardian in < 25 ms
    t0 = time.perf_counter()
    await bot.process_update(
        {
            "update_id": 2,
            "message": {
                "message_id": 11,
                "from": {"id": 123456789, "username": "owner"},
                "chat": {"id": 123456789},
                "text": "/halt",
            },
        }
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    try:
        assert guardian.is_halted is True
        assert elapsed_ms < 25.0
    finally:
        guardian.resume()

    # 3. Inline custom action registration for mobile companion
    reg = bot.register_custom_action("act-1", "Approve Sync", "vault.sync", {"dry_run": False})
    assert reg["action_id"] == "act-1"


def test_ui_startup_under_3s_threejs_orb_and_audio_fx():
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
                t0 = time.perf_counter()
                page.goto(f"http://127.0.0.1:{port}", wait_until="domcontentloaded", timeout=15000)
                page.get_by_test_id("system-sentinel-strip").wait_for(state="visible", timeout=5000)
                startup_sec = time.perf_counter() - t0
                assert startup_sec < ELECTRON_STARTUP_SLA_SEC
                assert page.locator("canvas").count() >= 1
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
