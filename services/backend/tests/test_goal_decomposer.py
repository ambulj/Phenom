"""
Unit & Integration Tests for Sub-Goal Decomposition & Parallel Execution (Milestone 60.0 - Phase 60-02).
Verifies:
- Sub-goal decomposition parsing & dependency assignment
- Cycle detection & automatic DAG sanitization
- SQLite checkpoint atomic writes, retrieval, and cleanup
- Concurrent execution of independent sub-goals via asyncio.gather
- Strict sequential ordering when dependencies are declared
- Thread-safe state aggregation under concurrent execution
- Resume-on-restart: completed sub-goals skipped using stored checkpoints
- Guardian emergency kill switch halt (< 25ms SLA)
"""

import time
import os
import asyncio
import pytest
from typing import Dict, Any, List

from services.backend.schemas.goal_schemas import (
    GoalStatus,
    GoalState,
    SubGoalPlan,
    GoalResult
)
from services.backend.goals.decomposer import SubGoalDecomposer
from services.backend.goals.checkpoint import GoalCheckpointManager
from services.backend.goals.executor import ParallelSubGoalExecutor
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.fixture
def temp_db_path(tmp_path):
    return str(tmp_path / "test_checkpoints.db")


@pytest.fixture(autouse=True)
def ensure_guardian_active():
    if guardian.is_halted:
        guardian.resume()
    yield
    if guardian.is_halted:
        guardian.resume()


# -------------------------------------------------------------
# Test 1: Sub-Goal Decomposition Schema & Dependency Assignment
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_subgoal_decomposition_parsing():
    decomposer = SubGoalDecomposer()

    # Sequential goal with "then"
    goal_text = "Clean up the Downloads folder then summarize disk usage after that send notification"
    sub_goals = await decomposer.decompose(goal_text)

    assert len(sub_goals) == 3
    assert sub_goals[0].name == "phase_1"
    assert sub_goals[0].depends_on == []
    assert sub_goals[1].name == "phase_2"
    assert sub_goals[1].depends_on == ["phase_1"]
    assert sub_goals[2].name == "phase_3"
    assert sub_goals[2].depends_on == ["phase_2"]

    # Parallel goal with "and also"
    par_goal = "Download stock market quotes and also check weather report"
    par_subs = await decomposer.decompose(par_goal)

    assert len(par_subs) == 2
    assert par_subs[0].depends_on == []
    assert par_subs[1].depends_on == []


# -------------------------------------------------------------
# Test 2: Cycle Detection & Automatic DAG Sanitization
# -------------------------------------------------------------
def test_cycle_detection_and_sanitization():
    decomposer = SubGoalDecomposer()

    # Cyclic dependency: A depends on B, B depends on A
    plans = [
        SubGoalPlan(name="A", description="Task A", depends_on=["B"]),
        SubGoalPlan(name="B", description="Task B", depends_on=["A"])
    ]
    sanitized = decomposer.validate_and_sanitize_dag(plans)

    # One of the cyclic edges must be removed
    a_deps = next(p.depends_on for p in sanitized if p.name == "A")
    b_deps = next(p.depends_on for p in sanitized if p.name == "B")
    assert not ("B" in a_deps and "A" in b_deps)


# -------------------------------------------------------------
# Test 3: SQLite Checkpoint Manager Atomic CRUD
# -------------------------------------------------------------
def test_checkpoint_manager_atomic_crud(temp_db_path):
    mgr = GoalCheckpointManager(db_path=temp_db_path)

    mgr.save_checkpoint("goal_1", "step_A", "completed", {"files": 42})
    mgr.save_checkpoint("goal_1", "step_B", "completed", "summarized")

    checkpoints = mgr.get_checkpoints("goal_1")
    assert len(checkpoints) == 2

    completed = mgr.get_completed_subgoals("goal_1")
    assert completed["step_A"] == {"files": 42}
    assert completed["step_B"] == "summarized"

    # Verify listing and cleanup
    assert "goal_1" in mgr.list_all_checkpoint_goals()
    mgr.clear_checkpoints("goal_1")
    assert len(mgr.get_checkpoints("goal_1")) == 0


# -------------------------------------------------------------
# Test 4: Concurrent Execution of Independent Sub-Goals
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_concurrent_independent_execution(temp_db_path):
    mgr = GoalCheckpointManager(db_path=temp_db_path)
    executor = ParallelSubGoalExecutor(checkpoint_mgr=mgr)

    state = GoalState(
        goal_id="goal_concurrent_1",
        goal_text="Two parallel tasks",
        sub_goals=[
            SubGoalPlan(name="par_1", description="Fetch telemetry", depends_on=[]),
            SubGoalPlan(name="par_2", description="Check calendar", depends_on=[])
        ]
    )

    execution_order = []

    async def mock_runner(sg: SubGoalPlan, pred_results: Dict[str, Any]) -> str:
        execution_order.append(f"{sg.name}_start")
        await asyncio.sleep(0.05)  # Simulate non-blocking I/O
        execution_order.append(f"{sg.name}_done")
        return f"result_of_{sg.name}"

    t0 = time.perf_counter()
    res = await executor.execute_subgoals(state, mock_runner)
    elapsed = time.perf_counter() - t0

    assert res.status == GoalStatus.COMPLETED
    assert len(res.steps) == 2
    # Both tasks started before either finished (interleaved concurrent start)
    assert execution_order.index("par_1_start") < execution_order.index("par_2_done")
    assert execution_order.index("par_2_start") < execution_order.index("par_1_done")
    # Concurrency verification bounded within realistic Windows fsync allowance
    assert elapsed < 0.6


# -------------------------------------------------------------
# Test 5: Sequential Execution Ordering when Dependencies Declared
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_sequential_dependent_execution(temp_db_path):
    mgr = GoalCheckpointManager(db_path=temp_db_path)
    executor = ParallelSubGoalExecutor(checkpoint_mgr=mgr)

    state = GoalState(
        goal_id="goal_dep_1",
        goal_text="Dependent chain",
        sub_goals=[
            SubGoalPlan(name="step_1", description="Produce data", depends_on=[]),
            SubGoalPlan(name="step_2", description="Consume data", depends_on=["step_1"])
        ]
    )

    pred_handoff = {}

    async def mock_runner(sg: SubGoalPlan, pred_results: Dict[str, Any]) -> str:
        if sg.name == "step_2":
            pred_handoff["received"] = pred_results.get("step_1")
        return f"output_{sg.name}"

    res = await executor.execute_subgoals(state, mock_runner)

    assert res.status == GoalStatus.COMPLETED
    assert pred_handoff["received"] == "output_step_1"


# -------------------------------------------------------------
# Test 6: Thread-Safe State Aggregation under Concurrent Sub-Goals
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_thread_safe_state_aggregation(temp_db_path):
    mgr = GoalCheckpointManager(db_path=temp_db_path)
    executor = ParallelSubGoalExecutor(checkpoint_mgr=mgr)

    sub_goals = [
        SubGoalPlan(name=f"worker_{i}", description=f"Worker task {i}", depends_on=[])
        for i in range(10)
    ]

    state = GoalState(
        goal_id="goal_race_1",
        goal_text="10 concurrent workers",
        sub_goals=sub_goals
    )

    async def fast_runner(sg: SubGoalPlan, preds: Dict[str, Any]) -> str:
        await asyncio.sleep(0.01)
        return f"done_{sg.name}"

    res = await executor.execute_subgoals(state, fast_runner)

    assert res.status == GoalStatus.COMPLETED
    # Exactly 10 steps added with no missing or corrupted entries
    assert len(res.steps) == 10
    assert state.current_step_index == 10
    step_names = {s.sub_goal_name for s in res.steps}
    assert len(step_names) == 10


# -------------------------------------------------------------
# Test 7: Goal Resumption from SQLite Checkpoint (Completed Skipped)
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_resume_from_sqlite_checkpoint(temp_db_path):
    mgr = GoalCheckpointManager(db_path=temp_db_path)

    # Pre-populate step_1 as already completed in checkpoint DB
    mgr.save_checkpoint("goal_resume_1", "step_1", "completed", "pre_existing_data")

    executor = ParallelSubGoalExecutor(checkpoint_mgr=mgr)
    state = GoalState(
        goal_id="goal_resume_1",
        goal_text="Resume interrupted execution",
        sub_goals=[
            SubGoalPlan(name="step_1", description="Initial scan", depends_on=[]),
            SubGoalPlan(name="step_2", description="Final action", depends_on=["step_1"])
        ]
    )

    executed_names = []

    async def mock_runner(sg: SubGoalPlan, preds: Dict[str, Any]) -> str:
        executed_names.append(sg.name)
        return f"result_of_{sg.name}"

    res = await executor.execute_subgoals(state, mock_runner)

    assert res.status == GoalStatus.COMPLETED
    # step_1 was pre-completed and should NOT be re-executed
    assert "step_1" not in executed_names
    assert "step_2" in executed_names


# -------------------------------------------------------------
# Test 8: Guardian Emergency Halt Aborting Parallel Waves (< 25ms SLA)
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_guardian_halt_parallel_execution(temp_db_path):
    mgr = GoalCheckpointManager(db_path=temp_db_path)
    executor = ParallelSubGoalExecutor(checkpoint_mgr=mgr)

    # 1. Pre-execution halt SLA benchmark (< 25ms hard SLA)
    guardian.trigger("Emergency halt before wave dispatch")
    state_pre = GoalState(
        goal_id="goal_guard_pre",
        goal_text="Halt before dispatch",
        sub_goals=[SubGoalPlan(name="pre_1", description="Task 1", depends_on=[])]
    )
    t0 = time.perf_counter()
    res_pre = await executor.execute_subgoals(state_pre, lambda sg, p: "never")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert res_pre.status == GoalStatus.FAILED
    assert "Guardian" in res_pre.error_message
    assert elapsed_ms < 25.0  # Strict SLA < 25ms

    # 2. Mid-execution halt inside worker
    guardian.resume()
    state_mid = GoalState(
        goal_id="goal_guard_mid",
        goal_text="Halt mid parallel wave",
        sub_goals=[
            SubGoalPlan(name="g1", description="Task 1", depends_on=[]),
            SubGoalPlan(name="g2", description="Task 2", depends_on=[])
        ]
    )

    async def halting_runner(sg: SubGoalPlan, preds: Dict[str, Any]) -> str:
        guardian.trigger("Emergency halt inside worker")
        return "never_reached"

    res_mid = await executor.execute_subgoals(state_mid, halting_runner)

    assert res_mid.status == GoalStatus.FAILED
    assert "Guardian" in res_mid.error_message
    guardian.resume()
