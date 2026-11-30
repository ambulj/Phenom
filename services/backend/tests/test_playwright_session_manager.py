"""
Unit tests for Sovereign Playwright Session Manager & Anti-Bot Sandboxed Context (Phase 55-01).
Verifies:
1. Ephemeral session lifecycle (launch, navigate, close).
2. Ad and tracker blocking route interception.
3. Zero-trace ephemeral directory cleanup upon session disposal.
4. Guardian Kill Switch emergency halt integration.
5. Safety tool registry registrations and risk tiers.
"""

import os
import shutil
import tempfile
import asyncio
import pytest
from pydantic import BaseModel

from services.backend.schemas.browser_copilot import (
    BrowserLaunchMode,
    SessionStatus,
    BrowserConfig,
    PageMetadata,
    NavigationResult,
    BrowserSessionSummary,
)
from services.backend.browser.playwright_session_manager import (
    session_manager,
    is_ad_or_tracker,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.tools.browser_session_tools import (
    launch_browser_session,
    navigate_browser_session,
    close_browser_session,
    inspect_browser_session_state,
)


@pytest.fixture(autouse=True)
async def ensure_guardian_reset():
    """Ensure Guardian Kill Switch is in normal state before and after each test, and cleanup sessions."""
    guardian._halted = False
    yield
    guardian._halted = False
    try:
        await session_manager.close_all_sessions()
    except Exception:
        pass


@pytest.mark.asyncio
async def test_ad_and_tracker_domain_pattern_matching():
    """Test ad and tracker regex pattern classifier."""
    assert is_ad_or_tracker("https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js") is True
    assert is_ad_or_tracker("https://www.google-analytics.com/analytics.js") is True
    assert is_ad_or_tracker("https://connect.facebook.net/en_US/fbevents.js") is True
    assert is_ad_or_tracker("https://securepubads.g.doubleclick.net/gampad/ads") is True
    assert is_ad_or_tracker("https://c.amazon-adsystem.com/aax2/apstag.js") is True
    assert is_ad_or_tracker("https://static.criteo.net/js/ld/ld.js") is True
    assert is_ad_or_tracker("https://browser.sentry.io/api/123/envelope/") is True

    # Benign domains must not be classified as ads/trackers
    assert is_ad_or_tracker("https://en.wikipedia.org/wiki/Artificial_intelligence") is False
    assert is_ad_or_tracker("https://github.com/microsoft/playwright") is False
    assert is_ad_or_tracker("https://news.ycombinator.com") is False
    assert is_ad_or_tracker("https://python.org") is False


@pytest.mark.asyncio
async def test_session_lifecycle_and_zero_trace_cleanup():
    """Test full session lifecycle: launch, navigation, and zero-trace directory cleanup."""
    config = BrowserConfig(
        mode=BrowserLaunchMode.HEADLESS,
        viewport_width=1024,
        viewport_height=768,
        ephemeral_profile=True,
    )

    # 1. Launch session
    summary = await session_manager.launch_session(config)
    session_id = summary.session_id

    assert summary.mode == BrowserLaunchMode.HEADLESS
    assert summary.status == SessionStatus.ACTIVE
    assert summary.ephemeral_data_dir is not None
    ephemeral_path = summary.ephemeral_data_dir
    assert os.path.exists(ephemeral_path)

    # 2. Navigate to inline HTML page with password field
    html_content = """
    <!DOCTYPE html>
    <html>
    <head><title>Test Sandboxed Page</title></head>
    <body>
        <h1>Phenom Test Portal</h1>
        <form>
            <input type="text" name="username" placeholder="Username" />
            <input type="password" name="password" placeholder="Password" />
        </form>
    </body>
    </html>
    """
    data_url = f"data:text/html;charset=utf-8,{html_content}"

    nav_result = await session_manager.navigate(session_id, data_url)
    assert nav_result.success is True
    assert nav_result.metadata.title == "Test Sandboxed Page"
    assert nav_result.metadata.has_password_fields is True
    assert nav_result.metadata.dom_content_loaded_ms >= 0

    # 3. Inspect session state
    inspected = session_manager.get_session_summary(session_id)
    assert inspected is not None
    assert inspected.page_title == "Test Sandboxed Page"

    # 4. Close session and verify zero-trace cleanup
    closed = await session_manager.close_session(session_id)
    assert closed is True
    assert session_manager.get_session_summary(session_id) is None

    # Ephemeral temporary directory MUST be removed from disk
    assert not os.path.exists(ephemeral_path)


@pytest.mark.asyncio
async def test_ad_blocking_interception():
    """Test that ad/tracker resources requested by a page are blocked."""
    config = BrowserConfig(
        mode=BrowserLaunchMode.HEADLESS,
        block_ads_and_trackers=True,
    )

    summary = await session_manager.launch_session(config)
    session_id = summary.session_id

    # Page attempting to load a script from a known tracker domain
    html_with_ad = """
    <!DOCTYPE html>
    <html>
    <head><title>Ad Block Page</title></head>
    <body>
        <h1>Content</h1>
        <script src="https://www.google-analytics.com/analytics.js"></script>
        <script src="https://static.criteo.net/js/ld/ld.js"></script>
    </body>
    </html>
    """
    data_url = f"data:text/html;charset=utf-8,{html_with_ad}"

    nav_result = await session_manager.navigate(session_id, data_url)
    assert nav_result.success is True

    # Verify at least one request was blocked
    session = session_manager._sessions.get(session_id)
    assert session is not None
    assert session.blocked_request_count >= 1

    await session_manager.close_session(session_id)


@pytest.mark.asyncio
async def test_guardian_kill_switch_emergency_halt():
    """Test that Guardian Kill Switch immediately terminates browser operations."""
    config = BrowserConfig(mode=BrowserLaunchMode.HEADLESS)
    summary = await session_manager.launch_session(config)
    session_id = summary.session_id

    # Trigger Guardian Kill Switch
    guardian.trigger(reason="test_browser_halt")
    assert guardian.is_halted is True

    # Navigation must be blocked immediately
    with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
        await session_manager.navigate(session_id, "data:text/html,<h1>Halt Test</h1>")

    # New session launch must be blocked immediately
    with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
        await session_manager.launch_session(config)

    # Reset guardian and cleanup
    guardian._halted = False
    await session_manager.close_session(session_id)


@pytest.mark.asyncio
async def test_registered_browser_session_tools():
    """Test Safety Engine tool definitions and classifications."""
    # Verify Tier classifications in registry
    launch_tool = registry.get("launch_browser_session")
    assert launch_tool is not None
    assert launch_tool.tier == 1

    nav_tool = registry.get("navigate_browser_session")
    assert nav_tool is not None
    assert nav_tool.tier == 1

    close_tool = registry.get("close_browser_session")
    assert close_tool is not None
    assert close_tool.tier == 1

    inspect_tool = registry.get("inspect_browser_session_state")
    assert inspect_tool is not None
    assert inspect_tool.tier == 0

    # Test tool invocation via tool functions
    launch_res = await launch_browser_session(mode="HEADLESS", block_ads=True)
    assert "session_id" in launch_res
    sid = launch_res["session_id"]

    inspect_res = await inspect_browser_session_state(session_id=sid)
    assert inspect_res["found"] is True
    assert inspect_res["session"]["session_id"] == sid

    close_res = await close_browser_session(session_id=sid)
    assert close_res["closed"] is True

    inspect_after = await inspect_browser_session_state(session_id=sid)
    assert inspect_after["found"] is False


@pytest.mark.asyncio
async def test_browser_launch_latency_sla():
    """Benchmark warm launch latency confirming < 1500ms SLA."""
    import time

    # Initialize warm driver
    await session_manager.initialize()

    t0 = time.perf_counter()
    summary = await session_manager.launch_session(
        BrowserConfig(mode=BrowserLaunchMode.HEADLESS)
    )
    launch_time_ms = (time.perf_counter() - t0) * 1000.0

    print(f"\n[BENCHMARK] Browser Launch Latency: {launch_time_ms:.2f}ms (SLA: < 1500ms)")
    assert launch_time_ms < 1500.0, f"Launch latency {launch_time_ms}ms exceeded 1500ms SLA"

    await session_manager.close_session(summary.session_id)

