"""
Unit & Integration Tests for Goal WebSocket Streaming & Soft-Warning Protocol (Milestone 60.0 - Phase 60-03).
Verifies:
- Real-time goal.stream event formatting and sub-50ms dispatch latency SLA
- goal.status transitions broadcast
- Remote goal cancellation via cancel_goal_by_id
- SoftWarningInterceptor 3-second countdown tick emission for destructive actions
- Cancellation during soft-warning window aborting execution with SoftWarningCancelledError
- Goal step history retrieval for reconnecting clients
- Full E2E simulation of goal loop streaming
"""

import time
import asyncio
import pytest
from typing import Dict, Any, List

from services.backend.schemas.goal_schemas import (
    GoalStatus,
    GoalStep,
    GoalStepType,
    GoalState,
    GoalResult
)
from services.backend.goals.goal_ws_router import (
    set_goal_broadcaster,
    register_active_goal,
    unregister_active_goal,
    cancel_goal_by_id,
    broadcast_goal_step,
    broadcast_goal_status,
    get_goal_step_history
)
from services.backend.goals.soft_warning import (
    SoftWarningInterceptor,
    SoftWarningCancelledError,
    DESTRUCTIVE_TOOLS
)
from services.backend.goals.orchestrator import ReActGoalOrchestrator


@pytest.fixture(autouse=True)
def reset_broadcaster():
    """Reset broadcaster hook before and after tests."""
    set_goal_broadcaster(None)
    yield
    set_goal_broadcaster(None)


# -------------------------------------------------------------
# Test 1: Real-Time goal.stream Event Formatting and Latency SLA (< 50ms)
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_goal_stream_event_formatting_and_latency():
    broadcasted_messages = []

    async def mock_broadcast(msg: Dict[str, Any]):
        broadcasted_messages.append(msg)

    set_goal_broadcaster(mock_broadcast)

    step = GoalStep(
        step_id="step_test_101",
        step_index=1,
        sub_goal_name="phase_alpha",
        step_type=GoalStepType.ACTION,
        tool_name="list_files",
        tool_args={"path": "C:\\Downloads"},
        duration_ms=12.5
    )

    t0 = time.perf_counter()
    await broadcast_goal_step("goal_stream_100", step)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    assert len(broadcasted_messages) == 1
    msg = broadcasted_messages[0]
    assert msg["type"] == "goal.stream"
    assert msg["payload"]["goal_id"] == "goal_stream_100"
    assert msg["payload"]["tool_name"] == "list_files"
    assert msg["payload"]["step_type"] == "action"
    assert latency_ms < 50.0  # Real-time streaming SLA < 50ms


# -------------------------------------------------------------
# Test 2: goal.status Event Broadcasting
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_goal_status_broadcasting():
    broadcasted_messages = []

    async def mock_broadcast(msg: Dict[str, Any]):
        broadcasted_messages.append(msg)

    set_goal_broadcaster(mock_broadcast)

    await broadcast_goal_status("goal_stat_01", GoalStatus.COMPLETED, summary="All tasks finished.")

    assert len(broadcasted_messages) == 1
    msg = broadcasted_messages[0]
    assert msg["type"] == "goal.status"
    assert msg["payload"]["status"] == "completed"
    assert msg["payload"]["summary"] == "All tasks finished."


# -------------------------------------------------------------
# Test 3: Remote Cancellation via cancel_goal_by_id
# -------------------------------------------------------------
def test_remote_cancellation_dispatch():
    class DummyOrchestrator:
        def __init__(self):
            self.cancelled = False

        def cancel(self):
            self.cancelled = True

    dummy = DummyOrchestrator()
    register_active_goal("goal_cancel_target", dummy)

    assert cancel_goal_by_id("goal_cancel_target") is True
    assert dummy.cancelled is True

    # Unknown goal returns False
    assert cancel_goal_by_id("non_existent_goal") is False

    unregister_active_goal("goal_cancel_target")
    assert cancel_goal_by_id("goal_cancel_target") is False


# -------------------------------------------------------------
# Test 4: Soft-Warning Destructive Action Countdown (3, 2, 1)
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_soft_warning_countdown_success():
    ticks_received = []

    async def mock_broadcast(msg: Dict[str, Any]):
        if msg.get("type") == "goal.soft_warning":
            ticks_received.append(msg["payload"]["seconds_remaining"])

    set_goal_broadcaster(mock_broadcast)

    interceptor = SoftWarningInterceptor(countdown_seconds=3)
    executed = False

    async def mock_action():
        nonlocal executed
        executed = True
        return "action_complete"

    # Fast test by setting countdown to 3 with mock sleep
    res = await interceptor.execute_guarded(
        goal_id="goal_warn_01",
        tool_name="delete_file",
        tool_args={"target_path": "C:\\temp\\junk.txt"},
        execute_fn=mock_action
    )

    assert res == "action_complete"
    assert executed is True
    assert ticks_received == [3, 2, 1]


# -------------------------------------------------------------
# Test 5: Soft-Warning Cancel Interception
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_soft_warning_cancel_interception():
    interceptor = SoftWarningInterceptor(countdown_seconds=3)
    cancel_event = asyncio.Event()

    async def cancel_after_1_tick():
        await asyncio.sleep(1.1)
        cancel_event.set()

    async def mock_action():
        return "should_never_run"

    asyncio.create_task(cancel_after_1_tick())

    with pytest.raises(SoftWarningCancelledError) as exc_info:
        await interceptor.execute_guarded(
            goal_id="goal_warn_cancel",
            tool_name="terminate_desktop_process",
            tool_args={"pid": 1234},
            execute_fn=mock_action,
            cancel_event=cancel_event
        )

    assert "cancelled by user" in str(exc_info.value)


# -------------------------------------------------------------
# Test 6: Reconnection Log Recovery via get_goal_step_history
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_goal_step_history_recovery():
    goal_id = "goal_history_recovery_01"
    register_active_goal(goal_id, None)

    step1 = GoalStep(
        step_id="step_rec_1",
        step_index=1,
        step_type=GoalStepType.THOUGHT,
        thought="First step of goal"
    )
    step2 = GoalStep(
        step_id="step_rec_2",
        step_index=2,
        step_type=GoalStepType.ACTION,
        tool_name="test_tool",
        tool_args={"a": 1}
    )

    await broadcast_goal_step(goal_id, step1)
    await broadcast_goal_step(goal_id, step2)

    history = get_goal_step_history(goal_id)
    assert len(history) == 2
    assert history[0]["step_id"] == "step_rec_1"
    assert history[1]["step_id"] == "step_rec_2"
    assert history[0]["thought"] == "First step of goal"
    assert history[1]["tool_name"] == "test_tool"


# -------------------------------------------------------------
# Test 7: Full E2E Streaming Simulation
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_e2e_goal_streaming_simulation():
    streamed_types = []

    async def mock_broadcaster(msg: Dict[str, Any]):
        streamed_types.append(msg.get("type"))

    set_goal_broadcaster(mock_broadcaster)
    orchestrator = ReActGoalOrchestrator()

    async def step_cb(step: GoalStep):
        await broadcast_goal_step("e2e_sim_goal", step)

    async def quick_decider(state: GoalState):
        return {
            "thought": "Direct answer complete.",
            "is_final": True,
            "result_summary": "Streaming simulation verified.",
            "tool_name": None,
            "tool_args": None
        }

    res = await orchestrator.run_goal(
        goal_text="E2E streaming test",
        source="desktop",
        step_callback=step_cb,
        decider=quick_decider
    )

    await broadcast_goal_status("e2e_sim_goal", res.status, summary=res.result_summary)

    assert res.status == GoalStatus.COMPLETED
    assert "goal.stream" in streamed_types
    assert "goal.status" in streamed_types
