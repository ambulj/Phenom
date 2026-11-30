"""
Phenom Autonomous ReAct Goal Orchestrator Schemas
Defines Pydantic models for goal state machines, ReAct steps, sub-goals, and execution outcomes.
"""

from enum import Enum
from typing import Dict, Any, List, Optional
import time
from pydantic import BaseModel, Field


class GoalStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SPIN_ABORT = "spin_abort"
    STUCK = "stuck"


class GoalStepType(str, Enum):
    THOUGHT = "thought"
    ACTION = "action"
    OBSERVATION = "observation"
    STATUS = "status"
    SUB_GOAL = "sub_goal"


class GoalStep(BaseModel):
    step_id: str = Field(description="Unique step identifier")
    step_index: int = Field(default=0, description="Sequential index within goal")
    sub_goal_name: Optional[str] = Field(default=None, description="Associated sub-goal if decomposed")
    step_type: GoalStepType = Field(description="Type of ReAct event")
    tool_name: Optional[str] = Field(default=None, description="Tool invoked if step is ACTION")
    tool_args: Optional[Dict[str, Any]] = Field(default=None, description="Arguments passed to tool")
    thought: Optional[str] = Field(default=None, description="Reasoning text if step is THOUGHT")
    observation: Optional[Any] = Field(default=None, description="Tool execution output or error")
    timestamp: float = Field(default_factory=time.time, description="Unix timestamp of step execution")
    duration_ms: float = Field(default=0.0, description="Step duration in milliseconds")


class SubGoalPlan(BaseModel):
    name: str = Field(description="Unique short name of the sub-goal")
    description: str = Field(description="Detailed objective of the sub-goal")
    depends_on: List[str] = Field(default_factory=list, description="List of sub-goal names that must complete first")
    status: GoalStatus = Field(default=GoalStatus.PENDING, description="Execution status")
    result: Optional[str] = Field(default=None, description="Final outcome or summary of sub-goal")


class GoalRiskAssessment(BaseModel):
    risk_level: str = Field(default="low", description="Assessed risk level: low, medium, high")
    is_destructive: bool = Field(default=False, description="Whether the tool call performs destructive operations")
    reason: str = Field(default="", description="Rationale for risk classification")


class GoalState(BaseModel):
    goal_id: str = Field(description="Unique UUID for this goal execution")
    goal_text: str = Field(description="Original user goal prompt")
    status: GoalStatus = Field(default=GoalStatus.PENDING, description="Overall goal state")
    model_used: str = Field(default="local-8b", description="Model selected for execution")
    current_step_index: int = Field(default=0, description="Counter of completed steps")
    steps: List[GoalStep] = Field(default_factory=list, description="Full linear execution history")
    sub_goals: List[SubGoalPlan] = Field(default_factory=list, description="Decomposed sub-goals if any")
    retry_count: int = Field(default=0, description="Consecutive retries on current step/sub-goal")
    cancelled: bool = Field(default=False, description="Cancellation flag")
    started_at: float = Field(default_factory=time.time, description="Start timestamp")
    completed_at: Optional[float] = Field(default=None, description="Completion timestamp")
    duration_ms: float = Field(default=0.0, description="Total execution duration in milliseconds")
    error_message: Optional[str] = Field(default=None, description="Terminal error message if failed")
    result_summary: Optional[str] = Field(default=None, description="High-level summary of outcome")


class GoalResult(BaseModel):
    goal_id: str
    goal_text: str
    status: GoalStatus
    total_steps: int
    duration_ms: float
    result_summary: Optional[str] = None
    error_message: Optional[str] = None
    steps: List[GoalStep] = Field(default_factory=list)


class GoalMemoryEntry(BaseModel):
    """Represents a persisted goal record in encrypted SQLite storage."""
    id: str = Field(description="Unique goal identifier")
    goal_text: str = Field(description="Original user goal prompt")
    status: GoalStatus = Field(description="Terminal or active execution status")
    model_used: Optional[str] = Field(default=None, description="Model identifier used for goal loop")
    started_at: float = Field(description="Epoch timestamp when goal execution began")
    completed_at: Optional[float] = Field(default=None, description="Epoch timestamp when goal reached terminal state")
    duration_ms: Optional[float] = Field(default=None, description="Total execution duration in milliseconds")


class GoalStepEntry(BaseModel):
    """Represents a single persisted goal step in encrypted SQLite storage."""
    id: str = Field(description="Unique step identifier")
    goal_id: str = Field(description="Parent goal identifier")
    sub_goal_name: Optional[str] = Field(default=None, description="Sub-goal name if part of a sub-goal plan")
    step_type: GoalStepType = Field(description="Type of step")
    tool_name: Optional[str] = Field(default=None, description="Tool name if this was a tool action")
    tool_args_json: Optional[str] = Field(default=None, description="JSON-serialized tool arguments")
    result_json: Optional[str] = Field(default=None, description="JSON-serialized observation or error result")
    timestamp: float = Field(description="Epoch timestamp when step occurred")
