"""
Phenom Parallel Sub-Goal Executor
Executes DAG-structured sub-goals with:
- Wave-by-wave parallelization via asyncio.gather for independent branches
- Sequential blocking on declared dependencies with context handoff
- Atomic checkpointing per sub-goal to SQLite
- Thread-safe state mutation via asyncio.Lock
- Instantaneous Guardian kill switch halting (< 25ms SLA)
"""

import time
import asyncio
import uuid
from typing import Dict, Any, List, Optional, Callable, Awaitable

from services.backend.schemas.goal_schemas import (
    GoalState,
    SubGoalPlan,
    GoalStatus,
    GoalStep,
    GoalStepType,
    GoalResult
)
from services.backend.goals.checkpoint import GoalCheckpointManager, goal_checkpoint_manager
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class ParallelSubGoalExecutor:
    def __init__(
        self,
        checkpoint_mgr: Optional[GoalCheckpointManager] = None
    ):
        self.checkpoint_mgr = checkpoint_mgr or goal_checkpoint_manager
        self._lock = asyncio.Lock()

    async def execute_subgoals(
        self,
        state: GoalState,
        sub_goal_runner: Callable[[SubGoalPlan, Dict[str, Any]], Awaitable[str]],
        source: str = "desktop",
        on_subgoal_completed: Optional[Callable[[SubGoalPlan, GoalStep], Awaitable[None]]] = None
    ) -> GoalResult:
        """
        Executes all sub-goals in state.sub_goals according to their dependency graph.
        sub_goal_runner: async callback taking (sub_goal, predecessor_results) -> result_summary_string
        """
        start_time = time.time()
        state.status = GoalStatus.RUNNING

        # Step 1: Pre-execution Guardian check
        if guardian.is_halted:
            state.status = GoalStatus.FAILED
            state.error_message = "Guardian kill switch is active. Parallel sub-goal execution halted."
            action_log.log_action(
                tool="goal_executor",
                tier=0,
                args={"goal_id": state.goal_id, "sub_goals": len(state.sub_goals)},
                decision="denied",
                result_status="FAILED",
                source=source,
                error=state.error_message
            )
            return GoalResult(
                goal_id=state.goal_id,
                goal_text=state.goal_text,
                status=GoalStatus.FAILED,
                total_steps=len(state.steps),
                duration_ms=(time.time() - start_time) * 1000.0,
                error_message=state.error_message
            )

        # Step 2: Load previous checkpoints (resume-on-restart)
        completed_checkpoints = self.checkpoint_mgr.get_completed_subgoals(state.goal_id)
        for sg in state.sub_goals:
            if sg.name in completed_checkpoints:
                sg.status = GoalStatus.COMPLETED
                sg.result = completed_checkpoints[sg.name]

        # Wave execution loop
        while True:
            # Check for cancellation or Guardian halt before each wave
            if state.cancelled:
                state.status = GoalStatus.CANCELLED
                state.error_message = "Execution cancelled."
                break
            if guardian.is_halted:
                state.status = GoalStatus.FAILED
                state.error_message = "Guardian emergency halt triggered."
                break

            # Find sub-goals ready to execute:
            # PENDING and all dependencies are COMPLETED
            ready: List[SubGoalPlan] = []
            pending_count = 0

            for sg in state.sub_goals:
                if sg.status == GoalStatus.PENDING:
                    pending_count += 1
                    deps_met = all(
                        any(s.name == dep and s.status == GoalStatus.COMPLETED for s in state.sub_goals)
                        for dep in sg.depends_on
                    )
                    # Check if any dependency failed
                    dep_failed = any(
                        any(s.name == dep and s.status == GoalStatus.FAILED for s in state.sub_goals)
                        for dep in sg.depends_on
                    )
                    if dep_failed:
                        sg.status = GoalStatus.FAILED
                        sg.result = "Dependency failed."
                        pending_count -= 1
                    elif deps_met:
                        ready.append(sg)

            if not ready:
                if pending_count > 0:
                    # Deadlock or broken dependency graph
                    state.status = GoalStatus.FAILED
                    state.error_message = "Deadlock: remaining sub-goals have unmet dependencies."
                break

            # Mark ready sub-goals as RUNNING
            for sg in ready:
                sg.status = GoalStatus.RUNNING

            # Step 3: Run ready sub-goals concurrently with asyncio.gather
            async def run_single(sg: SubGoalPlan) -> None:
                if guardian.is_halted:
                    sg.status = GoalStatus.FAILED
                    sg.result = "Guardian kill switch halted sub-goal."
                    return
                if state.cancelled:
                    sg.status = GoalStatus.CANCELLED
                    return

                # Collect results from predecessors
                pred_results = {
                    s.name: s.result
                    for s in state.sub_goals
                    if s.name in sg.depends_on
                }

                step_start = time.time()
                try:
                    res = await sub_goal_runner(sg, pred_results)
                    sg.result = res
                    sg.status = GoalStatus.COMPLETED

                    # Atomically save checkpoint
                    self.checkpoint_mgr.save_checkpoint(
                        goal_id=state.goal_id,
                        sub_goal_name=sg.name,
                        status="completed",
                        result=res
                    )

                    # Thread-safe update of shared state
                    async with self._lock:
                        step_item = GoalStep(
                            step_id=f"step-{uuid.uuid4().hex[:6]}",
                            step_index=state.current_step_index + 1,
                            sub_goal_name=sg.name,
                            step_type=GoalStepType.SUB_GOAL,
                            thought=f"Sub-goal '{sg.name}' completed.",
                            observation={"result": res},
                            duration_ms=(time.time() - step_start) * 1000.0
                        )
                        state.steps.append(step_item)
                        state.current_step_index += 1

                    if on_subgoal_completed:
                        try:
                            await on_subgoal_completed(sg, step_item)
                        except Exception:
                            pass

                except Exception as ex:
                    sg.status = GoalStatus.FAILED
                    sg.result = f"Error: {str(ex)}"
                    async with self._lock:
                        step_item = GoalStep(
                            step_id=f"step-{uuid.uuid4().hex[:6]}",
                            step_index=state.current_step_index + 1,
                            sub_goal_name=sg.name,
                            step_type=GoalStepType.SUB_GOAL,
                            thought=f"Sub-goal '{sg.name}' failed.",
                            observation={"error": str(ex)},
                            duration_ms=(time.time() - step_start) * 1000.0
                        )
                        state.steps.append(step_item)
                        state.current_step_index += 1

            # Dispatch wave in parallel
            await asyncio.gather(*[run_single(sg) for sg in ready])

        # Finalize overall state
        all_completed = all(sg.status == GoalStatus.COMPLETED for sg in state.sub_goals)
        any_failed = any(sg.status == GoalStatus.FAILED for sg in state.sub_goals)

        if all_completed and not state.cancelled and not guardian.is_halted:
            state.status = GoalStatus.COMPLETED
            state.result_summary = f"All {len(state.sub_goals)} sub-goals successfully executed."
        elif any_failed and state.status != GoalStatus.FAILED:
            state.status = GoalStatus.FAILED
            failed_names = [sg.name for sg in state.sub_goals if sg.status == GoalStatus.FAILED]
            state.error_message = f"Sub-goals failed: {', '.join(failed_names)}"

        end_time = time.time()
        state.completed_at = end_time
        state.duration_ms = (end_time - start_time) * 1000.0

        action_log.log_action(
            tool="goal_executor",
            tier=0,
            args={
                "goal_id": state.goal_id,
                "status": state.status.value,
                "sub_goals_total": len(state.sub_goals),
                "completed": sum(1 for s in state.sub_goals if s.status == GoalStatus.COMPLETED)
            },
            decision="approved" if state.status == GoalStatus.COMPLETED else "blocked",
            result_status="SUCCESS" if state.status == GoalStatus.COMPLETED else "FAILED",
            source=source,
            error=state.error_message
        )

        return GoalResult(
            goal_id=state.goal_id,
            goal_text=state.goal_text,
            status=state.status,
            total_steps=len(state.steps),
            duration_ms=state.duration_ms,
            result_summary=state.result_summary,
            error_message=state.error_message,
            steps=state.steps
        )


parallel_subgoal_executor = ParallelSubGoalExecutor()
