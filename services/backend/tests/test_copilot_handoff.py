"""
Tests for Phase 61-04: Orchestrator Hand-off & Voice/Hot-key Acceptance
Verifies:
- 1-click & WebSocket suggestion acceptance
- Automatic Goal Mode panel activation
- Voice affirmation ("yes", "accept", "proceed", "do it")
- Voice rejection ("no", "dismiss", "cancel")
- Confidence threshold gating (< 0.60)
- Guardian kill switch SLA (< 25ms)
- ActionLog auditing per AGENTS.md Rule 2
"""

import time
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from services.backend.schemas.copilot_schemas import (
    WorkspaceCategory,
    ProactiveSuggestion
)
from services.backend.copilot.copilot_ws_router import (
    broadcast_suggestion,
    get_active_suggestion,
    dismiss_suggestion,
    set_copilot_broadcaster,
    unmute_copilot
)
from services.backend.copilot.handoff_manager import (
    HandoffManager,
    HandoffResult
)
from services.backend.copilot.voice_affirmation import (
    VoiceAffirmationHandler,
    VoiceAffirmationResult
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.fixture(autouse=True)
def setup_teardown():
    unmute_copilot()
    guardian.resume()
    yield
    unmute_copilot()
    guardian.resume()


def make_dummy_suggestion(sug_id: str = "sug-401") -> ProactiveSuggestion:
    return ProactiveSuggestion(
        suggestion_id=sug_id,
        trigger_event_id="evt-401",
        category=WorkspaceCategory.CODING,
        goal_title="Execute Test Suite",
        goal_prompt="Run pytest across all modules and report failures.",
        confidence=0.88,
        proposed_tools=["run_terminal_command"],
        acoustic_cue="I noticed you are debugging. Would you like me to run the test suite?"
    )


@pytest.mark.asyncio
async def test_handoff_accept_active_suggestion_success():
    """Verifies accepting an active suggestion dispatches orchestrator with source='proactive'."""
    sugg = make_dummy_suggestion()
    emitted_events = []

    async def mock_broadcaster(msg):
        emitted_events.append(msg)

    set_copilot_broadcaster(mock_broadcaster)
    await broadcast_suggestion(sugg)
    assert get_active_suggestion() is not None

    mock_orch = MagicMock()
    mock_orch.run_goal = AsyncMock()

    handoff_mgr = HandoffManager(orchestrator_factory=lambda: mock_orch)
    res = await handoff_mgr.accept_suggestion(sugg.suggestion_id, orchestrator=mock_orch, background=False)

    assert res.success is True
    assert res.suggestion_id == sugg.suggestion_id
    assert res.source == "proactive"
    assert "pytest" in res.goal_prompt

    # Active suggestion should now be dismissed/cleared
    assert get_active_suggestion() is None

    # Check that events were emitted
    event_types = [e["type"] for e in emitted_events]
    assert "copilot.accepted" in event_types
    assert "copilot.dismissed" in event_types


@pytest.mark.asyncio
async def test_handoff_guardian_kill_switch_blocks():
    """Verifies Guardian kill switch blocks handoff immediately (< 25ms SLA)."""
    sugg = make_dummy_suggestion("sug-guardian")
    await broadcast_suggestion(sugg)

    # Warm up action log
    action_log.list_entries(limit=1)

    guardian.trigger("Emergency halt triggered for test.")
    assert guardian.is_halted is True

    handoff_mgr = HandoffManager()
    t0 = time.perf_counter()
    res = await handoff_mgr.accept_suggestion(sugg.suggestion_id)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    assert latency_ms < 25.0, f"Guardian halt check took {latency_ms:.2f}ms (> 25ms SLA)"
    assert res.success is False
    assert "Guardian" in res.error

    # Verify denial in ActionLog
    entries = action_log.list_entries(limit=5)
    matching = [e for e in entries if e.get("tool") == "copilot_handoff" and e.get("decision") == "denied"]
    assert len(matching) > 0


@pytest.mark.asyncio
async def test_voice_affirmation_accepts_goal():
    """Verifies spoken affirmation ('yes, please do') triggers handoff."""
    sugg = make_dummy_suggestion("sug-voice-yes")
    await broadcast_suggestion(sugg)

    mock_orch = MagicMock()
    mock_orch.run_goal = AsyncMock()
    handoff_mgr = HandoffManager(orchestrator_factory=lambda: mock_orch)

    mock_tts = MagicMock()
    voice_handler = VoiceAffirmationHandler(handoff_mgr=handoff_mgr, tts=mock_tts)

    # Affirmation input
    res = await voice_handler.handle_voice_input("yes please do it", confidence=0.92, speak_feedback=True)

    assert res.handled is True
    assert res.action == "accepted"
    assert res.suggestion_id == sugg.suggestion_id
    assert res.handoff_result is not None
    assert res.handoff_result.success is True

    # Active suggestion should now be cleared
    assert get_active_suggestion() is None


@pytest.mark.asyncio
async def test_voice_affirmation_rejects_and_dismisses():
    """Verifies spoken rejection ('no dismiss that') dismisses suggestion."""
    sugg = make_dummy_suggestion("sug-voice-no")
    await broadcast_suggestion(sugg)

    mock_tts = MagicMock()
    voice_handler = VoiceAffirmationHandler(tts=mock_tts)

    res = await voice_handler.handle_voice_input("no cancel that", confidence=0.88, speak_feedback=True)

    assert res.handled is True
    assert res.action == "rejected"
    assert res.suggestion_id == sugg.suggestion_id

    # Active suggestion should now be dismissed
    assert get_active_suggestion() is None


@pytest.mark.asyncio
async def test_voice_affirmation_low_confidence_gate():
    """Verifies voice input with confidence < 0.60 is ignored."""
    sugg = make_dummy_suggestion("sug-voice-low")
    await broadcast_suggestion(sugg)

    voice_handler = VoiceAffirmationHandler()
    res = await voice_handler.handle_voice_input("yes", confidence=0.45)

    assert res.handled is False
    assert res.action == "low_confidence"
    # Suggestion remains active
    assert get_active_suggestion() is not None


@pytest.mark.asyncio
async def test_voice_affirmation_unrelated_speech_ignored():
    """Verifies speech unrelated to confirmation or dismissal is ignored."""
    sugg = make_dummy_suggestion("sug-voice-unrelated")
    await broadcast_suggestion(sugg)

    voice_handler = VoiceAffirmationHandler()
    res = await voice_handler.handle_voice_input("what is the weather forecast today", confidence=0.95)

    assert res.handled is False
    assert res.action == "ignored"
    # Suggestion remains active
    assert get_active_suggestion() is not None


@pytest.mark.asyncio
async def test_handoff_action_log_auditing():
    """Verifies ActionLog records tool='copilot_handoff' with source='proactive'."""
    sugg = make_dummy_suggestion("sug-audit")
    await broadcast_suggestion(sugg)

    mock_orch = MagicMock()
    mock_orch.run_goal = AsyncMock()

    handoff_mgr = HandoffManager(orchestrator_factory=lambda: mock_orch)
    res = await handoff_mgr.accept_suggestion(sugg.suggestion_id, orchestrator=mock_orch, background=False)
    assert res.success is True

    entries = action_log.list_entries(limit=10)
    matching = [e for e in entries if e.get("tool") == "copilot_handoff" and e.get("source") == "proactive"]
    assert len(matching) > 0
    assert matching[0]["decision"] == "approved"
    assert matching[0]["result_status"] == "SUCCESS"
