"""
Tests for Phase 61-05: Feedback Learning, Dismissal Dampening & Safety Interlocks
Verifies:
- 2-strike dismissal dampening suppresses pattern for 24 hours
- Intervening acceptance resets dismissal strikes to 0
- Global 1-hour mute timer suppresses all suggestion broadcasts
- 50-cycle Guardian kill switch emergency halt SLA (< 25ms)
- Comprehensive ActionLog auditing across the proactive copilot lifecycle
"""

import time
import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock

from services.backend.schemas.copilot_schemas import (
    WorkspaceCategory,
    ProactiveSuggestion
)
from services.backend.copilot.dampener import (
    CopilotDismissalDampener,
    dampener
)
from services.backend.copilot.copilot_ws_router import (
    broadcast_suggestion,
    dismiss_suggestion,
    mute_copilot,
    unmute_copilot,
    is_muted,
    set_copilot_broadcaster
)
from services.backend.copilot.handoff_manager import HandoffManager
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.fixture(autouse=True)
def setup_teardown():
    unmute_copilot()
    dampener.clear()
    guardian.resume()
    yield
    unmute_copilot()
    dampener.clear()
    guardian.resume()


def make_test_suggestion(
    sug_id: str = "sug-safe-1",
    cat: WorkspaceCategory = WorkspaceCategory.CODING,
    tool: str = "run_terminal_command"
) -> ProactiveSuggestion:
    return ProactiveSuggestion(
        suggestion_id=sug_id,
        trigger_event_id="evt-safe-1",
        category=cat,
        goal_title="Execute Project Build",
        goal_prompt="Run build verification on current workspace.",
        confidence=0.89,
        proposed_tools=[tool],
        acoustic_cue="Build available. Run now?"
    )


@pytest.mark.asyncio
async def test_2_strike_dismissal_dampening():
    """Verifies 2 consecutive dismissals of a pattern suppresses it for 24 hours."""
    sugg1 = make_test_suggestion("sug-strike-1", tool="pytest_runner")
    sugg2 = make_test_suggestion("sug-strike-2", tool="pytest_runner")
    sugg3 = make_test_suggestion("sug-strike-3", tool="pytest_runner")

    # Broadcast 1st suggestion and dismiss it
    res1 = await broadcast_suggestion(sugg1)
    assert res1 is True
    await dismiss_suggestion(sugg1.suggestion_id, reason="user_dismissed")

    # Pattern should NOT be dampened yet (only 1 strike)
    assert dampener.is_dampened("coding", "pytest_runner") is False

    # Broadcast 2nd suggestion and dismiss it
    res2 = await broadcast_suggestion(sugg2)
    assert res2 is True
    await dismiss_suggestion(sugg2.suggestion_id, reason="user_dismissed")

    # 2 strikes reached: pattern MUST now be dampened for 24h
    assert dampener.is_dampened("coding", "pytest_runner") is True

    # 3rd suggestion with the same pattern MUST be suppressed by router
    res3 = await broadcast_suggestion(sugg3)
    assert res3 is False, "Broadcast should be suppressed for dampened pattern"


@pytest.mark.asyncio
async def test_dampening_expiration():
    """Verifies pattern becomes un-dampened after 24-hour expiration."""
    d = CopilotDismissalDampener(strike_limit=2, strike_window_sec=3600, dampen_duration_sec=86400)
    now = 100000.0

    d.record_dismissal("finance", "portfolio_tracker", now=now)
    assert d.is_dampened("finance", "portfolio_tracker", now=now) is False

    d.record_dismissal("finance", "portfolio_tracker", now=now + 60.0)
    # 2 strikes: dampened
    assert d.is_dampened("finance", "portfolio_tracker", now=now + 60.0) is True

    # After 12 hours (43200s): still dampened
    assert d.is_dampened("finance", "portfolio_tracker", now=now + 43200.0) is True

    # After 24.1 hours (86760s): expired!
    assert d.is_dampened("finance", "portfolio_tracker", now=now + 86760.0) is False


@pytest.mark.asyncio
async def test_acceptance_resets_dismissal_strikes():
    """Verifies that an acceptance resets consecutive dismissal strikes to 0."""
    sugg1 = make_test_suggestion("sug-reset-1", tool="linter")
    sugg2 = make_test_suggestion("sug-reset-2", tool="linter")
    sugg3 = make_test_suggestion("sug-reset-3", tool="linter")

    # Strike 1
    await broadcast_suggestion(sugg1)
    await dismiss_suggestion(sugg1.suggestion_id, reason="user_dismissed")
    assert dampener.is_dampened("coding", "linter") is False

    # Acceptance of pattern occurs
    mock_orch = MagicMock()
    mock_orch.run_goal = AsyncMock()
    handoff_mgr = HandoffManager(orchestrator_factory=lambda: mock_orch)

    await broadcast_suggestion(sugg2)
    res_acc = await handoff_mgr.accept_suggestion(sugg2.suggestion_id, orchestrator=mock_orch, background=False)
    assert res_acc.success is True

    # Strikes have been cleared. Another single dismissal must NOT trigger dampening!
    await broadcast_suggestion(sugg3)
    await dismiss_suggestion(sugg3.suggestion_id, reason="user_dismissed")
    assert dampener.is_dampened("coding", "linter") is False


@pytest.mark.asyncio
async def test_global_mute_suppresses_all_suggestions():
    """Verifies that mute_copilot(3600) suppresses all suggestions for 1 hour."""
    sugg = make_test_suggestion("sug-mute-test")

    mute_copilot(3600.0)
    assert is_muted() is True

    # Broadcast must be blocked
    res = await broadcast_suggestion(sugg)
    assert res is False

    # Unmute restores ability
    unmute_copilot()
    assert is_muted() is False

    res_restored = await broadcast_suggestion(sugg)
    assert res_restored is True


def test_guardian_kill_switch_50_cycle_benchmark():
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
    """Verifies ActionLog records entries across dampener and copilot operations."""
    dampener.record_dismissal("terminal", "git_push")
    dampener.record_dismissal("terminal", "git_push")
    assert dampener.is_dampened("terminal", "git_push") is True

    entries = action_log.list_entries(limit=10)
    dampened_entries = [
        e for e in entries
        if e.get("tool") == "copilot_dampener" and e.get("decision") == "approved"
    ]
    assert len(dampened_entries) > 0
    assert dampened_entries[0]["result_status"] == "SUCCESS"
