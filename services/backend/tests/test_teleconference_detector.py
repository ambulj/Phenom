"""
Unit Tests for Teleconference & Active Call Detector (Milestone 58.0 - Phase 2).
Verifies:
- Active call detection across Teams, Zoom, Discord, Meet
- Muted in call classification and microphone activity state
- Interruption safety invariant
- Sub-100ms execution performance SLA
- Safety Engine Tier 0 tool registration and Guardian kill switch compliance
"""

import time
import pytest

from services.backend.schemas.audio_environment import CallState
from services.backend.acoustic.teleconference_detector import TeleconferenceDetector
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.teleconference_tools  # Ensure registered


@pytest.fixture(autouse=True)
def cleanup_test_meeting():
    """Ensure mock meetings are cleared after each test."""
    TeleconferenceDetector.clear_test_meeting()
    yield
    TeleconferenceDetector.clear_test_meeting()


def test_detect_active_call_idle():
    """Verify idle state when no synthetic or active meeting is running."""
    res = TeleconferenceDetector.detect_active_call()
    assert res is not None
    # In a typical dev environment without an active call, this will be IDLE
    if not res.is_in_call:
        assert res.call_state == CallState.IDLE
        assert res.interruption_safe is True
        assert res.mic_active is False


def test_detect_active_call_synthetic_teams():
    """Verify detection of an active Microsoft Teams meeting."""
    TeleconferenceDetector.set_test_meeting(
        is_in_call=True,
        call_state=CallState.IN_CALL,
        app_name="Microsoft Teams",
        meeting_title="Q4 Sprint Retrospective | Microsoft Teams",
        mic_active=True,
    )

    res = TeleconferenceDetector.detect_active_call()
    assert res.is_in_call is True
    assert res.call_state == CallState.IN_CALL
    assert res.app_name == "Microsoft Teams"
    assert "Sprint Retrospective" in res.meeting_title
    assert res.mic_active is True
    assert res.interruption_safe is False  # Must not barge in!


def test_detect_active_call_synthetic_muted_zoom():
    """Verify detection of a Zoom meeting with microphone muted."""
    TeleconferenceDetector.set_test_meeting(
        is_in_call=True,
        call_state=CallState.MUTED_IN_CALL,
        app_name="Zoom",
        meeting_title="All-Hands Company Webinar (Muted)",
        mic_active=False,
    )

    res = TeleconferenceDetector.detect_active_call()
    assert res.is_in_call is True
    assert res.call_state == CallState.MUTED_IN_CALL
    assert res.app_name == "Zoom"
    assert res.mic_active is False
    assert res.interruption_safe is False


def test_sub_100ms_performance_sla():
    """Verify call detection executes well within 100ms SLA."""
    t0 = time.perf_counter()
    res = TeleconferenceDetector.detect_active_call()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    print(f"\n[SLA Benchmark] Teleconference Detection Latency: {elapsed_ms:.2f}ms (Target: < 100ms)")
    assert elapsed_ms < 100.0, f"Detection latency {elapsed_ms:.2f}ms exceeded 100ms SLA"


def test_registered_teleconference_tools():
    """Verify Tier 0 tool registration and preview function."""
    tool = registry.get("detect_teleconference_activity")
    assert tool is not None
    assert tool.tier == 0
    assert "teleconference" in tool.description
    prev = tool.preview_fn({})
    assert "[Tier 0]" in prev


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution returns status and respects Guardian kill switch."""
    tool = registry.get("detect_teleconference_activity")
    assert tool is not None

    res = await tool.handler_fn()
    assert res["status"] == "success"
    assert "result" in res
    assert "call_state" in res["result"]

    # Under Guardian halt
    guardian.trigger(reason="Test teleconference emergency halt")
    try:
        with pytest.raises(RuntimeError) as exc_info:
            await tool.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info.value)
    finally:
        guardian.resume()
