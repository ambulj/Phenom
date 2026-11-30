"""
Phenom Autonomous Multi-Step ReAct Goal Orchestrator Engine
Implements the core Thought -> Action -> Observation execution loop with:
- Model routing & Privacy Firewall
- Spin detection (consecutive identical tool calls abort)
- 3-retry stuck recovery & graceful fallback
- Guardian kill switch halting (< 25ms SLA)
- Full ActionLog auditing per AGENTS.md Rule 2 & SAFETY.md Section 133
"""

import os
import uuid
import time
import asyncio
from typing import Dict, Any, Optional, List, Callable, Awaitable

from services.backend.schemas.goal_schemas import (
    GoalStatus,
    GoalStepType,
    GoalStep,
    GoalState,
    GoalResult,
    GoalRiskAssessment,
    GoalMemoryEntry,
    GoalStepEntry
)
from services.backend.goals.spin_detector import SpinDetector, SpinAbortError
from services.backend.goals.model_router import GoalModelRouter, MODEL_LOCAL_8B
from services.backend.goals.goal_memory import GoalMemoryManager, goal_memory_manager
from services.backend.goals.context_injector import CrossGoalContextInjector, context_injector as default_context_injector
from services.backend.safety.engine import safety_engine, SafetyExecutionEngine
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.safety.registry import registry

DESTRUCTIVE_TOOLS = {
    "delete_file",
    "terminate_process",
    "kill_process",
    "empty_recycle_bin",
    "overwrite_file"
}


class ReActGoalOrchestrator:
    def __init__(
        self,
        engine: Optional[SafetyExecutionEngine] = None,
        model_router: Optional[GoalModelRouter] = None,
        spin_threshold: int = 3,
        max_retries: int = 3,
        memory_manager: Optional[GoalMemoryManager] = None,
        context_injector: Optional[CrossGoalContextInjector] = None
    ):
        self.safety_engine = engine or safety_engine
        self.model_router = model_router or GoalModelRouter()
        self.spin_detector = SpinDetector(threshold=spin_threshold)
        self.max_retries = max_retries
        self.memory_manager = memory_manager or goal_memory_manager
        self.context_injector = context_injector or default_context_injector
        self.state: Optional[GoalState] = None

    def _persist_step(self, step: GoalStep) -> None:
        """Persists a step atomically to encrypted SQLite storage."""
        if self.memory_manager and self.state:
            try:
                import json
                tool_args_str = json.dumps(step.tool_args) if step.tool_args else None
                result_str = json.dumps(step.observation) if step.observation else None
                self.memory_manager.append_step(
                    GoalStepEntry(
                        id=step.step_id,
                        goal_id=self.state.goal_id,
                        sub_goal_name=step.sub_goal_name,
                        step_type=step.step_type,
                        tool_name=step.tool_name,
                        tool_args_json=tool_args_str,
                        result_json=result_str,
                        timestamp=time.time()
                    )
                )
            except Exception:
                pass

    def cancel(self) -> None:
        """Sets cancellation flag to abort execution on next loop boundary."""
        if self.state:
            self.state.cancelled = True

    def assess_step_risk(self, tool_name: str, tool_args: Dict[str, Any]) -> GoalRiskAssessment:
        """Evaluates step risk and checks for destructive actions."""
        is_destr = tool_name in DESTRUCTIVE_TOOLS or any("delete" in k or "kill" in k for k in tool_args.keys())
        tier = registry.get_tier(tool_name, tool_args)
        if tier >= 2 or is_destr:
            return GoalRiskAssessment(
                risk_level="high",
                is_destructive=is_destr,
                reason=f"Tool '{tool_name}' is high-risk or destructive (Tier {tier})."
            )
        elif tier == 1:
            return GoalRiskAssessment(
                risk_level="medium",
                is_destructive=False,
                reason=f"Tool '{tool_name}' modifies system state (Tier 1)."
            )
        return GoalRiskAssessment(
            risk_level="low",
            is_destructive=False,
            reason=f"Tool '{tool_name}' is read-only inspection (Tier 0)."
        )

    async def run_goal(
        self,
        goal_text: str,
        source: str = "desktop",
        max_steps: int = 50,
        step_callback: Optional[Callable[[GoalStep], Awaitable[None]]] = None,
        decider: Optional[Callable[[GoalState], Awaitable[Dict[str, Any]]]] = None
    ) -> GoalResult:
        """
        Executes a multi-step ReAct goal loop to completion or terminal state.
        decider: Async function taking current GoalState and returning:
          {
            "thought": str,
            "is_final": bool,
            "result_summary": Optional[str],
            "tool_name": Optional[str],
            "tool_args": Optional[Dict[str, Any]]
          }
        """
        start_time = time.time()
        goal_id = f"goal-{uuid.uuid4().hex[:8]}"
        self.spin_detector.reset()

        # Pre-execution Guardian check
        if guardian.is_halted:
            action_log.log_action(
                tool="goal_orchestrator",
                tier=0,
                args={"goal_id": goal_id, "goal": goal_text[:80]},
                decision="denied",
                result_status="FAILED",
                source=source,
                error="Guardian kill switch is active. Goal cannot start."
            )
            return GoalResult(
                goal_id=goal_id,
                goal_text=goal_text,
                status=GoalStatus.FAILED,
                total_steps=0,
                duration_ms=(time.time() - start_time) * 1000.0,
                error_message="Guardian kill switch is active. Operation halted."
            )

        # Model Routing
        selected_model, model_rationale = self.model_router.select_model(goal_text, source=source)

        # Initialize State
        self.state = GoalState(
            goal_id=goal_id,
            goal_text=goal_text,
            status=GoalStatus.RUNNING,
            model_used=selected_model,
            current_step_index=0,
            started_at=start_time
        )

        # Context Recall & Privacy-Gated Injection
        if self.context_injector:
            try:
                self.context_injector.recall_context(
                    goal_text,
                    target_model=selected_model,
                    source=source
                )
            except Exception:
                pass

        # Persist Initial Goal Master Record
        if self.memory_manager:
            try:
                self.memory_manager.save_goal(
                    GoalMemoryEntry(
                        id=goal_id,
                        goal_text=goal_text,
                        status=GoalStatus.RUNNING,
                        model_used=selected_model,
                        started_at=start_time
                    )
                )
            except Exception:
                pass

        action_log.log_action(
            tool="goal_orchestrator",
            tier=0,
            args={"goal_id": goal_id, "goal": goal_text[:80], "model": selected_model, "rationale": model_rationale},
            decision="approved",
            result_status="SUCCESS",
            source=source
        )

        step_counter = 0

        while step_counter < max_steps:
            # Check 1: Cancellation
            if self.state.cancelled:
                self.state.status = GoalStatus.CANCELLED
                self.state.error_message = "Goal cancelled by user or Guardian."
                action_log.log_action(
                    tool="goal_orchestrator",
                    tier=0,
                    args={"goal_id": goal_id, "steps_completed": step_counter},
                    decision="approved",
                    result_status="SUCCESS",
                    source=source,
                    error="Goal cancelled."
                )
                break

            # Check 2: Guardian Kill Switch
            if guardian.is_halted:
                self.state.status = GoalStatus.FAILED
                self.state.error_message = "Guardian emergency kill switch triggered mid-goal."
                action_log.log_action(
                    tool="goal_orchestrator",
                    tier=0,
                    args={"goal_id": goal_id, "steps_completed": step_counter},
                    decision="denied",
                    result_status="FAILED",
                    source=source,
                    error="Guardian emergency halt."
                )
                break

            # Step Reasoning: Call decider or default plan
            decision = None
            if decider:
                try:
                    decision = await decider(self.state)
                except Exception as ex:
                    self.state.retry_count += 1
                    if self.state.retry_count >= self.max_retries:
                        self.state.status = GoalStatus.STUCK
                        self.state.error_message = f"Decider failed after {self.max_retries} attempts: {str(ex)}"
                        break
                    continue
            else:
                # Default baseline stub decider (completes immediately if no decider supplied)
                decision = {
                    "thought": "No custom decider provided. Marking goal as evaluated.",
                    "is_final": True,
                    "result_summary": f"Completed initial evaluation for: {goal_text}",
                    "tool_name": None,
                    "tool_args": None
                }

            thought_text = decision.get("thought", "")
            is_final = decision.get("is_final", False)
            tool_name = decision.get("tool_name")
            tool_args = decision.get("tool_args") or {}

            # Record Thought Step
            thought_step = GoalStep(
                step_id=f"step-{uuid.uuid4().hex[:6]}",
                step_index=step_counter + 1,
                step_type=GoalStepType.THOUGHT,
                thought=thought_text,
                duration_ms=0.0
            )
            self.state.steps.append(thought_step)
            self._persist_step(thought_step)
            step_counter += 1
            self.state.current_step_index = step_counter

            if step_callback:
                await step_callback(thought_step)

            # Check if Goal Complete
            if is_final:
                self.state.status = GoalStatus.COMPLETED
                self.state.result_summary = decision.get("result_summary", "Goal successfully completed.")
                break

            # Execute Action
            if tool_name:
                action_step_id = f"step-{uuid.uuid4().hex[:6]}"
                action_step = GoalStep(
                    step_id=action_step_id,
                    step_index=step_counter + 1,
                    step_type=GoalStepType.ACTION,
                    tool_name=tool_name,
                    tool_args=tool_args,
                    thought=thought_text
                )
                self.state.steps.append(action_step)
                self._persist_step(action_step)
                step_counter += 1
                self.state.current_step_index = step_counter

                if step_callback:
                    await step_callback(action_step)

                # Check Spin Detector
                if self.spin_detector.record_call(tool_name, tool_args):
                    self.state.status = GoalStatus.SPIN_ABORT
                    self.state.error_message = f"Loop spin detected: '{tool_name}' invoked 3 consecutive times with identical parameters."
                    action_log.log_action(
                        tool=tool_name,
                        tier=registry.get_tier(tool_name, tool_args),
                        args=tool_args,
                        decision="blocked",
                        result_status="FAILED",
                        source=source,
                        error=self.state.error_message
                    )
                    break

                # Risk Assessment
                risk = self.assess_step_risk(tool_name, tool_args)

                # Execute Tool through Safety Layer
                tool_start = time.time()
                tool_result = None
                exec_error = None
                try:
                    tool_result = await self.safety_engine.execute_tool(
                        tool_name=tool_name,
                        raw_args=tool_args,
                        source=f"goal:{goal_id}"
                    )
                except Exception as ex:
                    exec_error = str(ex)

                tool_duration = (time.time() - tool_start) * 1000.0

                if exec_error:
                    self.state.retry_count += 1
                    obs_step = GoalStep(
                        step_id=f"step-{uuid.uuid4().hex[:6]}",
                        step_index=step_counter + 1,
                        step_type=GoalStepType.OBSERVATION,
                        tool_name=tool_name,
                        observation={"error": exec_error, "retry_attempt": self.state.retry_count},
                        duration_ms=tool_duration
                    )
                    self.state.steps.append(obs_step)
                    self._persist_step(obs_step)
                    step_counter += 1
                    self.state.current_step_index = step_counter

                    if step_callback:
                        await step_callback(obs_step)

                    if self.state.retry_count >= self.max_retries:
                        self.state.status = GoalStatus.STUCK
                        self.state.error_message = f"Goal execution stuck after {self.max_retries} failed retries on '{tool_name}': {exec_error}"
                        action_log.log_action(
                            tool="goal_orchestrator",
                            tier=0,
                            args={"goal_id": goal_id, "failed_tool": tool_name, "retries": self.state.retry_count},
                            decision="blocked",
                            result_status="FAILED",
                            source=source,
                            error=self.state.error_message
                        )
                        break
                else:
                    # Tool Success
                    self.state.retry_count = 0
                    obs_step = GoalStep(
                        step_id=f"step-{uuid.uuid4().hex[:6]}",
                        step_index=step_counter + 1,
                        step_type=GoalStepType.OBSERVATION,
                        tool_name=tool_name,
                        observation=tool_result,
                        duration_ms=tool_duration
                    )
                    self.state.steps.append(obs_step)
                    self._persist_step(obs_step)
                    step_counter += 1
                    self.state.current_step_index = step_counter

                    if step_callback:
                        await step_callback(obs_step)

        # Max steps exceeded check
        if step_counter >= max_steps and self.state.status == GoalStatus.RUNNING:
            self.state.status = GoalStatus.STUCK
            self.state.error_message = f"Max step limit ({max_steps}) reached without completing goal."

        # Finalize
        end_time = time.time()
        self.state.completed_at = end_time
        self.state.duration_ms = (end_time - start_time) * 1000.0

        if self.memory_manager:
            try:
                self.memory_manager.update_goal_status(
                    goal_id=goal_id,
                    status=self.state.status.value,
                    completed_at=end_time,
                    duration_ms=self.state.duration_ms
                )
            except Exception:
                pass

        action_log.log_action(
            tool="goal_orchestrator",
            tier=0,
            args={"goal_id": goal_id, "status": self.state.status.value, "total_steps": len(self.state.steps)},
            decision="approved" if self.state.status == GoalStatus.COMPLETED else "blocked",
            result_status="SUCCESS" if self.state.status == GoalStatus.COMPLETED else "FAILED",
            source=source,
            error=self.state.error_message
        )

        return GoalResult(
            goal_id=self.state.goal_id,
            goal_text=self.state.goal_text,
            status=self.state.status,
            total_steps=len(self.state.steps),
            duration_ms=self.state.duration_ms,
            result_summary=self.state.result_summary,
            error_message=self.state.error_message,
            steps=self.state.steps
        )
