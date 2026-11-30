"""
Unit & Integration Tests for ReAct Goal Orchestrator (Milestone 60.0 - Phase 60-01).
Verifies:
- Goal schemas serialization and validation
- Thought -> Action -> Observation execution loop
- Spin detector aborting on 3 consecutive identical calls (SPIN_ABORT)
- Stuck recovery with 3 retries (STUCK)
- Model router selecting Local 8B vs Cloud Nemotron based on complexity
- Privacy firewall strictly blocking cloud routing for private data / PII
- Guardian emergency kill switch halt (< 25ms SLA)
- ActionLog auditing of all goal lifecycle events
- Mid-goal cancellation
"""

import time
import pytest
from pydantic import BaseModel, Field

from services.backend.schemas.goal_schemas import (
    GoalStatus,
    GoalStepType,
    GoalStep,
    GoalState,
    GoalResult,
    SubGoalPlan
)
from services.backend.goals.spin_detector import SpinDetector, SpinAbortError
from services.backend.goals.model_router import (
    GoalModelRouter,
    MODEL_LOCAL_8B,
    MODEL_CLOUD_NEMOTRON
)
from services.backend.goals.orchestrator import ReActGoalOrchestrator
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry, ToolDefinition
from services.backend.safety.engine import safety_engine
from services.backend.safety.action_log import action_log


# Mock Tools Setup
class MockInspectionArgs(BaseModel):
    query: str = Field(default="test")

class MockSearchArgs(BaseModel):
    keyword: str = Field(default="query")

class MockFailingArgs(BaseModel):
    fail_code: int = Field(default=500)


def mock_inspect_preview(args):
    return f"Mock inspecting: {args.get('query')}"

def mock_inspect_handler(query: str = "test"):
    return {"status": "ok", "items": [f"item_{query}_1", f"item_{query}_2"]}

def mock_failing_preview(args):
    return "Failing tool preview"

def mock_failing_handler(fail_code: int = 500):
    raise RuntimeError(f"Simulated hardware failure: {fail_code}")


@pytest.fixture(scope="module", autouse=True)
def setup_test_tools():
    """Register test tools into registry once for test suite."""
    if "test_goal_inspect" not in registry.list_all():
        registry.register_tool_def(ToolDefinition(
            name="test_goal_inspect",
            tier=0,
            description="Mock inspection tool for goal testing",
            args_schema=MockInspectionArgs,
            preview_fn=mock_inspect_preview,
            handler_fn=mock_inspect_handler
        ))
    if "test_goal_failing" not in registry.list_all():
        registry.register_tool_def(ToolDefinition(
            name="test_goal_failing",
            tier=0,
            description="Mock failing tool for stuck testing",
            args_schema=MockFailingArgs,
            preview_fn=mock_failing_preview,
            handler_fn=mock_failing_handler
        ))
    yield


@pytest.fixture(autouse=True)
def ensure_guardian_active():
    """Ensure guardian is not halted before each test."""
    if guardian.is_halted:
        guardian.resume()
    yield
    if guardian.is_halted:
        guardian.resume()


# -------------------------------------------------------------
# Test 1: Goal Schemas Serialization & Validation
# -------------------------------------------------------------
def test_goal_schemas_serialization():
    state = GoalState(
        goal_id="goal-test-01",
        goal_text="List files in downloads and organize them",
        status=GoalStatus.RUNNING,
        model_used=MODEL_LOCAL_8B
    )
    step = GoalStep(
        step_id="step-1",
        step_index=1,
        step_type=GoalStepType.THOUGHT,
        thought="I need to inspect the directory first."
    )
    state.steps.append(step)

    data = state.model_dump()
    assert data["goal_id"] == "goal-test-01"
    assert data["status"] == "running"
    assert len(data["steps"]) == 1
    assert data["steps"][0]["step_type"] == "thought"

    res = GoalResult(
        goal_id=state.goal_id,
        goal_text=state.goal_text,
        status=GoalStatus.COMPLETED,
        total_steps=1,
        duration_ms=45.2,
        result_summary="Files inspected and summarized."
    )
    assert res.status == GoalStatus.COMPLETED
    assert res.duration_ms == 45.2


# -------------------------------------------------------------
# Test 2: Basic ReAct Loop Execution (Thought -> Action -> Observation -> Done)
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_react_loop_basic_execution():
    orchestrator = ReActGoalOrchestrator()
    iteration = 0

    async def test_decider(state: GoalState):
        nonlocal iteration
        iteration += 1
        if iteration == 1:
            return {
                "thought": "Let's inspect the files first.",
                "is_final": False,
                "tool_name": "test_goal_inspect",
                "tool_args": {"query": "documents"}
            }
        else:
            return {
                "thought": "I have the inspection data. Goal is complete.",
                "is_final": True,
                "result_summary": "Successfully inspected documents.",
                "tool_name": None,
                "tool_args": None
            }

    recorded_steps = []
    async def step_cb(step: GoalStep):
        recorded_steps.append(step.step_type)

    result = await orchestrator.run_goal(
        goal_text="Check my documents folder",
        source="test",
        max_steps=10,
        step_callback=step_cb,
        decider=test_decider
    )

    assert result.status == GoalStatus.COMPLETED
    assert result.total_steps >= 3  # Thought 1 -> Action 1 -> Observation 1 -> Thought 2
    assert "Successfully inspected" in result.result_summary
    assert GoalStepType.THOUGHT in recorded_steps
    assert GoalStepType.ACTION in recorded_steps
    assert GoalStepType.OBSERVATION in recorded_steps


# -------------------------------------------------------------
# Test 3: Spin Detector Aborting on 3 Consecutive Identical Calls
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_spin_detector_aborts_on_3_repeats():
    orchestrator = ReActGoalOrchestrator(spin_threshold=3)

    # Decider keeps calling the exact same tool with the exact same args
    async def spinning_decider(state: GoalState):
        return {
            "thought": "I will inspect again.",
            "is_final": False,
            "tool_name": "test_goal_inspect",
            "tool_args": {"query": "identical_args"}
        }

    result = await orchestrator.run_goal(
        goal_text="Infinite spinning task",
        source="test_spin",
        max_steps=10,
        decider=spinning_decider
    )

    assert result.status == GoalStatus.SPIN_ABORT
    assert "Loop spin detected" in result.error_message
    assert "3 consecutive times" in result.error_message


# -------------------------------------------------------------
# Test 4: Stuck Recovery with 3 Retries
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_stuck_recovery_after_3_retries():
    orchestrator = ReActGoalOrchestrator(max_retries=3)

    async def failing_decider(state: GoalState):
        return {
            "thought": f"Attempting tool call with retry count {state.retry_count}",
            "is_final": False,
            "tool_name": "test_goal_failing",
            "tool_args": {"fail_code": 500 + state.retry_count}
        }

    result = await orchestrator.run_goal(
        goal_text="Task that fails repeatedly",
        source="test_stuck",
        max_steps=10,
        decider=failing_decider
    )

    assert result.status == GoalStatus.STUCK
    assert "stuck after 3 failed retries" in result.error_message


# -------------------------------------------------------------
# Test 5: Model Router - Complexity Classification
# -------------------------------------------------------------
def test_model_router_complexity_routing():
    router = GoalModelRouter()

    # Simple task -> Local 8B
    model, reason = router.select_model("Explain how to sort a list in Python", source="test")
    assert model == MODEL_LOCAL_8B
    assert "simple" in reason or "Direct" in reason

    # Complex multi-step reasoning -> Cloud Nemotron
    complex_prompt = "Explain and synthesize an architectural research strategy and analyze tradeoffs between microservices"
    model, reason = router.select_model(complex_prompt, source="test")
    assert model == MODEL_CLOUD_NEMOTRON
    assert "Cloud Nemotron" in reason


# -------------------------------------------------------------
# Test 6: Model Router - Privacy Firewall
# -------------------------------------------------------------
def test_model_router_privacy_firewall():
    router = GoalModelRouter()

    # Contains Aadhaar ID / secret
    private_prompt = "Research market trends for user with Aadhaar 2345 6789 0123 and analyze strategy"
    model, reason = router.select_model(private_prompt, source="test")

    # MUST be strictly confined to Local 8B despite having "research" and "strategy" keywords
    assert model == MODEL_LOCAL_8B
    assert "Privacy Firewall" in reason


# -------------------------------------------------------------
# Test 7: Guardian Emergency Kill Switch Halt (< 25ms SLA)
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_guardian_kill_switch_halt_sla():
    orchestrator = ReActGoalOrchestrator()

    # Pre-execution halt test
    guardian.trigger("Emergency test halt")
    t0 = time.perf_counter()
    result = await orchestrator.run_goal(
        goal_text="Run under active kill switch",
        source="test_guardian"
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert result.status == GoalStatus.FAILED
    assert "Guardian kill switch is active" in result.error_message
    assert elapsed_ms < 25.0  # Hard SLA under 25ms

    # Resume and test mid-execution halt
    guardian.resume()
    step_count = 0

    async def mid_halt_decider(state: GoalState):
        nonlocal step_count
        step_count += 1
        if step_count == 2:
            guardian.trigger("Mid-goal kill switch triggered")
        return {
            "thought": "Continuing execution...",
            "is_final": False,
            "tool_name": "test_goal_inspect",
            "tool_args": {"query": f"mid_halt_{step_count}"}
        }

    t0 = time.perf_counter()
    mid_result = await orchestrator.run_goal(
        goal_text="Halt mid flight",
        source="test_guardian_mid",
        max_steps=10,
        decider=mid_halt_decider
    )
    elapsed_mid_ms = (time.perf_counter() - t0) * 1000.0

    assert mid_result.status == GoalStatus.FAILED
    assert "Guardian" in mid_result.error_message
    guardian.resume()


# -------------------------------------------------------------
# Test 8: ActionLog Records Goal Lifecycle Events
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_action_log_auditing():
    orchestrator = ReActGoalOrchestrator()

    async def single_step_decider(state: GoalState):
        return {
            "thought": "Single step completion.",
            "is_final": True,
            "result_summary": "Auditing verified.",
            "tool_name": None,
            "tool_args": None
        }

    res = await orchestrator.run_goal(
        goal_text="Audit trail test goal",
        source="audit_test",
        decider=single_step_decider
    )
    assert res.status == GoalStatus.COMPLETED

    # Check that ActionLog has logged events for this goal
    recent_logs = action_log.list_entries(limit=20)
    goal_logs = [l for l in recent_logs if l.get("tool") == "goal_orchestrator"]
    assert len(goal_logs) >= 2  # At least goal_start and goal_complete


# -------------------------------------------------------------
# Test 9: Cancellation Flag Aborts Running Loop Cleanly
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_cancellation_aborts_cleanly():
    orchestrator = ReActGoalOrchestrator()

    async def cancelling_decider(state: GoalState):
        orchestrator.cancel()  # Trigger cancel
        return {
            "thought": "I will proceed with an inspection.",
            "is_final": False,
            "tool_name": "test_goal_inspect",
            "tool_args": {"query": "cancel_test"}
        }

    result = await orchestrator.run_goal(
        goal_text="Cancel me immediately",
        source="test_cancel",
        max_steps=10,
        decider=cancelling_decider
    )

    assert result.status == GoalStatus.CANCELLED
    assert "cancelled by user" in result.error_message
