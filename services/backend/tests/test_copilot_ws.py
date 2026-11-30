"""
Verification Suite for Phase 61-03: Ambient Suggestion Banner & Copilot WebSocket Router
Tests:
- Sub-50ms WebSocket dispatch latency SLA for copilot.suggestion events
- Suggestion broadcast formatting and client reconnection caching
- Global 1-hour mute timer suppressing broadcasts
- Suggestion dismissal clearing active cached state
- Acoustic TTS speech feedback on proposals
- Guardian kill switch emergency halt SLA (< 25ms)
"""

import time
import asyncio
import pytest
from typing import List, Dict, Any

from services.backend.schemas.copilot_schemas import (
    ProactiveSuggestion,
    WorkspaceCategory
)
from services.backend.copilot.copilot_ws_router import (
    set_copilot_broadcaster,
    broadcast_suggestion,
    dismiss_suggestion,
    mute_copilot,
    unmute_copilot,
    is_muted,
    get_active_suggestion
)
from services.backend.safety.guardian import guardian


class MockTTS:
    def __init__(self):
        self.spoken: List[str] = []

    def speak(self, text: str) -> None:
        self.spoken.append(text)


@pytest.fixture(autouse=True)
def clean_copilot_router():
    """Ensures router state and Guardian state are clean before and after each test."""
    guardian.resume()
    unmute_copilot()
    set_copilot_broadcaster(None)
    yield
    guardian.resume()
    unmute_copilot()
    set_copilot_broadcaster(None)


def create_sample_suggestion(sug_id: str = "sug-ws-01") -> ProactiveSuggestion:
    return ProactiveSuggestion(
        suggestion_id=sug_id,
        trigger_event_id="evt-ws-01",
        category=WorkspaceCategory.CODING,
        goal_title="Execute pytest suite for main.py",
        goal_prompt="Run pytest across workspace and summarize failures",
        confidence=0.89,
        proposed_tools=["run_command", "read_file"],
        acoustic_cue="Shall I run the pytest suite for main.py, sir?"
    )


@pytest.mark.asyncio
async def test_broadcast_suggestion_formatting_and_latency():
    """Verifies that suggestion broadcast emits copilot.suggestion with sub-50ms latency SLA."""
    dispatched_messages: List[Dict[str, Any]] = []

    async def mock_broadcaster(msg: Dict[str, Any]):
        dispatched_messages.append(msg)

    set_copilot_broadcaster(mock_broadcaster)
    sug = create_sample_suggestion()

    t0 = time.perf_counter()
    ok = await broadcast_suggestion(sug)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    assert latency_ms < 50.0  # Sub-50ms SLA
    assert ok is True
    assert len(dispatched_messages) == 1

    msg = dispatched_messages[0]
    assert msg["type"] == "copilot.suggestion"
    assert msg["payload"]["suggestion_id"] == "sug-ws-01"
    assert msg["payload"]["confidence"] == 0.89
    assert msg["payload"]["category"] == "coding"


@pytest.mark.asyncio
async def test_broadcast_suppressed_when_muted():
    """Verifies that active mute timer suppresses proposal broadcasts."""
    dispatched_messages: List[Dict[str, Any]] = []

    async def mock_broadcaster(msg: Dict[str, Any]):
        dispatched_messages.append(msg)

    set_copilot_broadcaster(mock_broadcaster)

    # 1. Mute for 1 hour (3600s)
    mute_until = mute_copilot(3600.0)
    assert is_muted() is True
    assert mute_until > time.time()

    sug = create_sample_suggestion("sug-muted")
    ok = await broadcast_suggestion(sug)

    assert ok is False
    assert len(dispatched_messages) == 0
    assert get_active_suggestion() is None

    # 2. Unmute and retry
    unmute_copilot()
    assert is_muted() is False

    ok_after = await broadcast_suggestion(sug)
    assert ok_after is True
    assert len(dispatched_messages) == 1


@pytest.mark.asyncio
async def test_broadcast_suppressed_on_guardian_halt():
    """Verifies that Guardian halt prevents suggestion broadcast (< 25ms SLA)."""
    dispatched_messages: List[Dict[str, Any]] = []

    async def mock_broadcaster(msg: Dict[str, Any]):
        dispatched_messages.append(msg)

    set_copilot_broadcaster(mock_broadcaster)

    t0 = time.perf_counter()
    guardian.trigger("Emergency halt during broadcast")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0
    assert halt_duration_ms < 25.0

    sug = create_sample_suggestion("sug-halted")
    ok = await broadcast_suggestion(sug)

    assert ok is False
    assert len(dispatched_messages) == 0


@pytest.mark.asyncio
async def test_dismiss_suggestion_clears_active():
    """Verifies that dismissing a suggestion emits copilot.dismissed and clears active state."""
    dispatched_messages: List[Dict[str, Any]] = []

    async def mock_broadcaster(msg: Dict[str, Any]):
        dispatched_messages.append(msg)

    set_copilot_broadcaster(mock_broadcaster)
    sug = create_sample_suggestion("sug-dismiss-01")
    await broadcast_suggestion(sug)

    assert get_active_suggestion() is not None

    dismissed = await dismiss_suggestion("sug-dismiss-01", reason="user_click")
    assert dismissed is True
    assert get_active_suggestion() is None

    assert len(dispatched_messages) == 2
    assert dispatched_messages[1]["type"] == "copilot.dismissed"
    assert dispatched_messages[1]["payload"]["suggestion_id"] == "sug-dismiss-01"


@pytest.mark.asyncio
async def test_get_active_suggestion_for_reconnect():
    """Verifies that reconnecting clients can recover the currently active suggestion."""
    sug = create_sample_suggestion("sug-reconnect-01")
    await broadcast_suggestion(sug)

    active = get_active_suggestion()
    assert active is not None
    assert active["suggestion_id"] == "sug-reconnect-01"
    assert active["goal_title"] == "Execute pytest suite for main.py"


@pytest.mark.asyncio
async def test_acoustic_cue_speaks_via_tts():
    """Verifies that speak_cue triggers verbal speech feedback via TTS."""
    mock_tts = MockTTS()
    sug = create_sample_suggestion("sug-tts-01")

    await broadcast_suggestion(sug, speak_cue=True, tts=mock_tts)

    assert len(mock_tts.spoken) == 1
    assert "Shall I run the pytest suite" in mock_tts.spoken[0]
