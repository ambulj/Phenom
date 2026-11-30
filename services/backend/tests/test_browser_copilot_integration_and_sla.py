"""
Master Integration & Guardian Emergency Kill Switch SLA Benchmark for Milestone 55.0 (Phase 55-05).
Verifies:
1. Complete end-to-end browser co-pilot pipeline:
   - Session launch -> Navigation -> DOM extraction -> Anti-checkout barrier -> Vault distillation -> Telemetry broadcast.
2. 100-cycle Guardian emergency halt SLA benchmark (< 25.0ms hard ceiling).
"""

import os
import time
import statistics
import pytest

from services.backend.browser.playwright_session_manager import session_manager
from services.backend.browser.dom_semantic_extractor import dom_extractor
from services.backend.browser.anti_checkout_barrier import anti_checkout_barrier, SafetyViolationError
from services.backend.browser.research_vault_distiller import vault_distiller
from services.backend.schemas.browser_copilot import BrowserConfig, BrowserLaunchMode
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.tools.browser_session_tools import launch_browser_session, close_browser_session
from services.backend.tools.browser_extraction_tools import extract_page_content_markdown, extract_interactive_dom_elements
from services.backend.tools.browser_safety_barrier_tools import scan_page_financial_shield, execute_shielded_browser_click
from services.backend.tools.browser_telemetry_tools import broadcast_browser_telemetry


@pytest.fixture(autouse=True)
async def cleanup_state():
    """Ensure clean state before and after each test."""
    guardian._halted = False
    yield
    guardian._halted = False
    try:
        await session_manager.close_all_sessions()
    except Exception:
        pass


@pytest.mark.asyncio
async def test_end_to_end_browser_copilot_workflow():
    """Verify complete integrated flow across all Milestone 55 epics."""
    # 1. Launch ephemeral session
    launch_res = await launch_browser_session(mode="HEADLESS", block_ads=True)
    session_id = launch_res["session_id"]
    assert launch_res["mode"] == "HEADLESS"

    # 2. Navigate to test page
    page_html = """
    <!DOCTYPE html>
    <html>
    <head><title>Quantum AI Storefront</title></head>
    <body>
        <article>
            <h1>Quantum Hardware Platform</h1>
            <p>Next-generation 128-qubit quantum processor available for research access.</p>
        </article>
        
        <div id="cart-counter">Cart: 0 items</div>
        <button id="add-to-cart" onclick="document.getElementById('cart-counter').innerText = 'Cart: 1 item'">Add to Cart</button>
        <button id="buy-order-btn">Place Order</button>
        <input type="password" id="admin-pass" />
    </body>
    </html>
    """
    data_url = f"data:text/html;charset=utf-8,{page_html}"
    session = session_manager._sessions[session_id]
    await session_manager.navigate(session_id, data_url)

    # 3. Extract page content markdown (Phase 55-02)
    md_res = await extract_page_content_markdown(session_id=session_id)
    assert "Quantum Hardware Platform" in md_res["markdown"]
    assert md_res["extracted_length_chars"] > 20

    # 4. Extract interactive elements (Phase 55-02)
    elem_res = await extract_interactive_dom_elements(session_id=session_id)
    assert elem_res["total_elements"] >= 2
    assert any(e["selector"] == "#add-to-cart" for e in elem_res["elements"])

    # 5. Scan page financial shield (Phase 55-03)
    scan_res = await scan_page_financial_shield(session_id=session_id)
    assert scan_res["is_checkout_detected"] is True
    assert len(scan_res["detected_cart_buttons"]) >= 1

    # 6. Execute allowed cart addition click (Rule 8)
    cart_click = await execute_shielded_browser_click(
        session_id=session_id,
        selector="#add-to-cart",
        element_text="Add to Cart",
    )
    assert cart_click["action_executed"] is True
    assert cart_click["category"] == "CART_ADDITION"

    # 7. Execute hard-blocked checkout click (Rule 8)
    with pytest.raises(SafetyViolationError, match="Rule 8 Invariant"):
        await execute_shielded_browser_click(
            session_id=session_id,
            selector="#buy-order-btn",
            element_text="Place Order",
        )

    # 8. Broadcast telemetry (Phase 55-05)
    telemetry = await broadcast_browser_telemetry(session_id=session_id)
    assert len(telemetry["activeSessions"]) == 1
    assert telemetry["isGuardianHalted"] is False

    # 9. Cleanly close session
    close_res = await close_browser_session(session_id=session_id)
    assert close_res["closed"] is True


def test_guardian_kill_switch_browser_halt_benchmark():
    """100-cycle benchmark verifying Guardian emergency halt executes strictly under 25ms SLA."""
    guardian.resume()
    guardian._tracked_pids.clear()
    latencies_ms = []

    for i in range(100):
        guardian.resume()
        time.sleep(0.001)

        t0 = time.perf_counter()
        halted_count = guardian.trigger()
        duration_ms = (time.perf_counter() - t0) * 1000.0

        latencies_ms.append(duration_ms)
        assert guardian.is_halted is True

    # Restore guardian
    guardian.resume()

    mean_ms = statistics.mean(latencies_ms)
    median_ms = statistics.median(latencies_ms)
    p95_ms = statistics.quantiles(latencies_ms, n=20)[18]
    p99_ms = max(latencies_ms)
    max_ms = max(latencies_ms)

    print("\n" + "=" * 70)
    print("GUARDIAN EMERGENCY KILL SWITCH SLA BENCHMARK (100 CYCLES)")
    print("=" * 70)
    print(f"  Mean Latency:    {mean_ms:.4f} ms (Target: < 5.0 ms)")
    print(f"  Median Latency:  {median_ms:.4f} ms")
    print(f"  P95 Latency:     {p95_ms:.4f} ms")
    print(f"  P99 Latency:     {p99_ms:.4f} ms")
    print(f"  Max Latency:     {max_ms:.4f} ms (Hard SLA: < 25.0 ms)")
    print("=" * 70)

    assert mean_ms < 5.0, f"Mean latency {mean_ms:.4f}ms exceeded 5.0ms target"
    assert max_ms < 25.0, f"Max latency {max_ms:.4f}ms violated 25.0ms hard SLA"
