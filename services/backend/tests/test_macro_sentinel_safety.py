"""
Tests for Phase 62-05: CyberHUD Macro Timeline, Visual Debugger & Safety Interlocks
Verifies:
- Real-time WebSocket step telemetry dispatch latency (< 50ms SLA)
- WebSocket handle_play_request dispatch and status streaming
- 50-cycle Guardian kill switch emergency halt benchmark (< 25ms SLA)
- Full ActionLog lifecycle auditing per AGENTS.md Rule 2
"""

import os
import time
import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock

from services.backend.schemas.macro_schemas import (
    SemanticActionType,
    SemanticMacroStep,
    MacroDefinition
)
from services.backend.automation.macro_storage import SemanticMacroStorage
from services.backend.automation.desktop_uia_executor import set_mock_dispatch_mode
from services.backend.automation.macro_ws_router import (
    set_macro_ws_broadcaster,
    broadcast_playback_step,
    broadcast_playback_status,
    handle_play_request
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

TEST_DB = os.path.abspath("services/backend/data/test_sentinel_macros.db")


@pytest.fixture(autouse=True)
def setup_teardown():
    guardian.resume()
    set_mock_dispatch_mode(True)
    yield
    guardian.resume()
    set_mock_dispatch_mode(False)


@pytest.mark.asyncio
async def test_macro_ws_router_sub_50ms_dispatch_latency():
    """Verifies WebSocket step and status broadcasts complete in < 50ms SLA."""
    emitted = []

    async def mock_broadcaster(msg):
        emitted.append(msg)

    set_macro_ws_broadcaster(mock_broadcaster)

    # 1. Step broadcast timing
    t0 = time.perf_counter()
    await broadcast_playback_step(
        macro_name="test_macro",
        step_index=0,
        total_steps=5,
        step_data={"action": "click", "coords": (100, 200)},
        status="success"
    )
    step_latency_ms = (time.perf_counter() - t0) * 1000.0
    assert step_latency_ms < 50.0, f"Step broadcast took {step_latency_ms:.2f}ms (> 50ms SLA)"

    # 2. Status broadcast timing
    t1 = time.perf_counter()
    await broadcast_playback_status("test_macro", "completed")
    status_latency_ms = (time.perf_counter() - t1) * 1000.0
    assert status_latency_ms < 50.0, f"Status broadcast took {status_latency_ms:.2f}ms (> 50ms SLA)"

    assert len(emitted) == 2
    assert emitted[0]["type"] == "macro.playback_step"
    assert emitted[1]["type"] == "macro.playback_status"


@pytest.mark.asyncio
async def test_handle_play_request_via_socket_routing():
    """Verifies that handle_play_request triggers steps and broadcasts status events."""
    from services.backend.automation.macro_storage import macro_storage

    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_CLICK,
        fallback_coords=(80, 80),
        delay_ms=10
    )
    macro = MacroDefinition(name="socket_flow", steps=[step])
    macro_storage.save_macro(macro)

    events = []

    async def mock_broadcaster(msg):
        events.append(msg)

    set_macro_ws_broadcaster(mock_broadcaster)

    res = await handle_play_request("socket_flow", speed=2.0)
    assert res.status == "completed"
    assert res.steps_executed == 1

    event_types = [e["type"] for e in events]
    assert "macro.playback_status" in event_types
    assert "macro.playback_step" in event_types


def test_50_cycle_guardian_kill_switch_benchmark():
    """Benchmarks 50 cycles of Guardian emergency stop to prove SLA < 25ms."""
    durations = []

    for i in range(50):
        guardian.resume()
        t0 = time.perf_counter()
        guardian.trigger(f"Benchmark iteration {i}")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        durations.append(elapsed_ms)
        assert guardian.is_halted is True
        assert elapsed_ms < 25.0, f"Iteration {i} took {elapsed_ms:.2f}ms (> 25ms SLA)"

    avg_ms = sum(durations) / len(durations)
    max_ms = max(durations)
    assert max_ms < 25.0, f"Max halt time {max_ms:.2f}ms exceeded 25ms SLA"
    assert avg_ms < 5.0, f"Average halt time {avg_ms:.2f}ms was unexpectedly high"


@pytest.mark.asyncio
async def test_action_log_complete_lifecycle_auditing():
    """Verifies complete ActionLog audit records for macro execution."""
    from services.backend.automation.macro_storage import macro_storage
    from services.backend.automation.macro_playback_sentinel import macro_playback_sentinel

    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_KEY_COMBO,
        key_combo="enter",
        delay_ms=10
    )
    macro = MacroDefinition(name="audit_lifecycle", steps=[step])
    macro_storage.save_macro(macro)

    await macro_playback_sentinel.play_macro("audit_lifecycle")

    entries = action_log.list_entries(limit=10)
    matching = [e for e in entries if e.get("tool") == "macro_playback"]
    assert len(matching) > 0
    assert matching[0]["result_status"] == "SUCCESS"
