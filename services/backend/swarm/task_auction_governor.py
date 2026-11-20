"""
Task Auction Governor & VRAM Allocator for Phenom Swarm.
Milestone 53: Project MULTI-AGENT LOCAL SWARM & CODEBASE REFACTORING CO-PILOT
Requirements: SWARM-02.1

Guarantees:
- Strict <= 5.5 GB (5632 MB) VRAM budget ceiling enforcement for NVIDIA RTX 3050 Laptop GPU.
- Role-based task auctioning (ARCHITECT, CODER, REVIEWER, TESTER) across local 8B models.
- Priority queue management with automatic VRAM reclamation on task completion or failure.
- Guardian kill switch (<25ms SLA) emergency halt resetting all active VRAM allocations.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from typing import Dict, List, Optional

from services.backend.safety.guardian import guardian
from services.backend.schemas.swarm_refactor import (
    AgentRole,
    RefactorTask,
    TaskBid,
    TaskPriority,
    TaskStatus,
    VRAMBudgetStatus,
)

logger = logging.getLogger("phenom.swarm.task_auction_governor")

MAX_VRAM_BUDGET_MB: int = 5632  # 5.5 GB VRAM ceiling


class TaskAuctionGovernor:
    """
    Allocates refactoring tasks across local subagents strictly adhering
    to hardware VRAM constraints (<= 5.5 GB).
    """

    def __init__(self, total_vram_budget_mb: int = MAX_VRAM_BUDGET_MB):
        self.total_vram_budget_mb = total_vram_budget_mb
        self._lock = threading.RLock()
        self._tasks: Dict[str, RefactorTask] = {}
        self._allocations: Dict[str, int] = {}  # agent_id -> allocated_vram_mb
        self._task_allocations: Dict[str, int] = {}  # task_id -> allocated_vram_mb
        self._task_to_agent: Dict[str, str] = {}  # task_id -> agent_id

        # Register Guardian kill switch listener
        try:
            guardian.add_state_callback(self._on_guardian_state_change)
        except Exception as e:
            logger.warning("Could not register Guardian callback in TaskAuctionGovernor: %s", e)

    def _on_guardian_state_change(self, state: str) -> None:
        """Emergency halt callback from Guardian kill switch."""
        if state == "HALTED":
            self.emergency_halt()

    def emergency_halt(self) -> None:
        """Instantly zero VRAM allocations and cancel all in-flight tasks (<25ms SLA)."""
        with self._lock:
            for task in self._tasks.values():
                if task.status in (TaskStatus.PENDING, TaskStatus.AUCTIONING, TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS):
                    task.status = TaskStatus.CANCELLED
                    task.updated_at = time.time()
            self._allocations.clear()
            self._task_allocations.clear()
            self._task_to_agent.clear()
            logger.warning("Guardian emergency halt executed in TaskAuctionGovernor: VRAM zeroized.")

    @property
    def allocated_vram_mb(self) -> int:
        with self._lock:
            return sum(self._allocations.values())

    @property
    def available_vram_mb(self) -> int:
        with self._lock:
            return max(0, self.total_vram_budget_mb - self.allocated_vram_mb)

    def submit_task(
        self,
        title: str,
        description: str,
        role_required: AgentRole = AgentRole.CODER,
        priority: TaskPriority = TaskPriority.MEDIUM,
        target_files: Optional[List[str]] = None,
        estimated_vram_mb: int = 1024,
        enclave_id: Optional[str] = None,
    ) -> RefactorTask:
        """
        Submit a new refactoring task to the auction queue.
        Enforces that task VRAM estimate cannot exceed total device budget.
        """
        if guardian.is_halted:
            raise RuntimeError("Cannot submit refactor task: Guardian kill switch is active.")

        if estimated_vram_mb > self.total_vram_budget_mb:
            raise ValueError(
                f"Requested VRAM ({estimated_vram_mb} MB) exceeds maximum hardware budget ({self.total_vram_budget_mb} MB)."
            )

        with self._lock:
            task = RefactorTask(
                task_id=f"tsk_{uuid.uuid4().hex[:8]}",
                title=title,
                description=description,
                role_required=role_required,
                priority=priority,
                target_files=target_files or [],
                estimated_vram_mb=estimated_vram_mb,
                enclave_id=enclave_id,
                status=TaskStatus.PENDING,
            )
            self._tasks[task.task_id] = task
            logger.info("Task submitted: %s (priority: %s, role: %s, VRAM: %d MB)", task.task_id, priority, role_required, estimated_vram_mb)
            return task

    def place_bid(
        self,
        task_id: str,
        agent_id: str,
        role: AgentRole,
        estimated_vram_mb: int,
        score: float = 1.0,
        model_name: str = "phenom-jarvis:latest",
    ) -> TaskBid:
        """Submit a bid for a pending refactor task."""
        if guardian.is_halted:
            raise RuntimeError("Cannot place bid: Guardian kill switch is active.")

        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                raise KeyError(f"Task '{task_id}' not found.")
            if task.status not in (TaskStatus.PENDING, TaskStatus.AUCTIONING):
                raise ValueError(f"Task '{task_id}' is not accepting bids (current status: {task.status}).")

            bid = TaskBid(
                task_id=task_id,
                agent_id=agent_id,
                role=role,
                model_name=model_name,
                estimated_vram_mb=estimated_vram_mb,
                score=score,
            )
            task.bids.append(bid)
            task.status = TaskStatus.AUCTIONING
            task.updated_at = time.time()
            return bid

    def auction_task(self, task_id: str) -> Optional[RefactorTask]:
        """
        Run auction logic for a specific task against available VRAM budget.
        Assigns the highest-scoring matching bid if VRAM fits within 5.5 GB limit.
        """
        if guardian.is_halted:
            raise RuntimeError("Cannot auction task: Guardian kill switch is active.")

        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                raise KeyError(f"Task '{task_id}' not found.")

            if task.status in (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED):
                return task

            # If no bids were placed, synthesize an autonomous subagent bid matching role_required
            if not task.bids:
                synth_agent_id = f"agent_{task.role_required.value.lower()}_{uuid.uuid4().hex[:4]}"
                synth_bid = TaskBid(
                    task_id=task_id,
                    agent_id=synth_agent_id,
                    role=task.role_required,
                    estimated_vram_mb=task.estimated_vram_mb,
                    score=1.0,
                )
                task.bids.append(synth_bid)

            # Filter bids matching required role
            valid_bids = [b for b in task.bids if b.role == task.role_required]
            if not valid_bids:
                valid_bids = task.bids

            # Sort by highest score first, then lowest VRAM
            valid_bids.sort(key=lambda b: (-b.score, b.estimated_vram_mb))
            winning_bid = valid_bids[0]

            # VRAM Budget Ceiling Check: SWARM-02.1
            required_vram = winning_bid.estimated_vram_mb
            if required_vram > self.available_vram_mb:
                logger.warning(
                    "Task %s auction deferred: required %d MB > available %d MB (allocated: %d/%d MB)",
                    task_id,
                    required_vram,
                    self.available_vram_mb,
                    self.allocated_vram_mb,
                    self.total_vram_budget_mb,
                )
                task.status = TaskStatus.PENDING
                task.updated_at = time.time()
                return None

            # Winning bid allocation
            task.assigned_agent_id = winning_bid.agent_id
            task.estimated_vram_mb = required_vram
            task.status = TaskStatus.ASSIGNED
            task.updated_at = time.time()

            # Record allocation
            current_agent_alloc = self._allocations.get(winning_bid.agent_id, 0)
            self._allocations[winning_bid.agent_id] = current_agent_alloc + required_vram
            self._task_allocations[task_id] = required_vram
            self._task_to_agent[task_id] = winning_bid.agent_id

            logger.info(
                "Task %s assigned to %s (%s). VRAM allocated: %d MB (Total allocated: %d/%d MB)",
                task_id,
                winning_bid.agent_id,
                winning_bid.role,
                required_vram,
                self.allocated_vram_mb,
                self.total_vram_budget_mb,
            )
            return task

    def start_task(self, task_id: str) -> RefactorTask:
        """Mark assigned task as IN_PROGRESS."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                raise KeyError(f"Task '{task_id}' not found.")
            if task.status != TaskStatus.ASSIGNED:
                raise ValueError(f"Task '{task_id}' must be ASSIGNED before starting (current: {task.status}).")
            task.status = TaskStatus.IN_PROGRESS
            task.updated_at = time.time()
            return task

    def complete_task(self, task_id: str, success: bool = True) -> RefactorTask:
        """
        Complete a task and reclaim its VRAM budget immediately.
        Optionally triggers next pending tasks in queue.
        """
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                raise KeyError(f"Task '{task_id}' not found.")

            # Reclaim VRAM
            vram = self._task_allocations.pop(task_id, 0)
            agent_id = self._task_to_agent.pop(task_id, None)
            if agent_id and agent_id in self._allocations:
                self._allocations[agent_id] = max(0, self._allocations[agent_id] - vram)
                if self._allocations[agent_id] == 0:
                    del self._allocations[agent_id]

            task.status = TaskStatus.COMPLETED if success else TaskStatus.FAILED
            task.updated_at = time.time()

            logger.info(
                "Task %s marked %s. Reclaimed %d MB VRAM. Available VRAM: %d/%d MB",
                task_id,
                task.status,
                vram,
                self.available_vram_mb,
                self.total_vram_budget_mb,
            )

            # Attempt to auction any queued pending tasks
            self._process_queue_unlocked()
            return task

    def cancel_task(self, task_id: str, reason: str = "") -> RefactorTask:
        """Cancel a task and release allocated VRAM."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                raise KeyError(f"Task '{task_id}' not found.")

            vram = self._task_allocations.pop(task_id, 0)
            agent_id = self._task_to_agent.pop(task_id, None)
            if agent_id and agent_id in self._allocations:
                self._allocations[agent_id] = max(0, self._allocations[agent_id] - vram)
                if self._allocations[agent_id] == 0:
                    del self._allocations[agent_id]

            task.status = TaskStatus.CANCELLED
            task.updated_at = time.time()
            return task

    def _process_queue_unlocked(self) -> None:
        """Try auctioning pending tasks sorted by priority (CRITICAL -> LOW)."""
        priority_order = {
            TaskPriority.CRITICAL: 0,
            TaskPriority.HIGH: 1,
            TaskPriority.MEDIUM: 2,
            TaskPriority.LOW: 3,
        }
        pending = [
            t for t in self._tasks.values()
            if t.status in (TaskStatus.PENDING, TaskStatus.AUCTIONING)
        ]
        pending.sort(key=lambda t: (priority_order.get(t.priority, 9), t.created_at))

        for task in pending:
            if self.available_vram_mb >= task.estimated_vram_mb:
                self.auction_task(task.task_id)

    def get_vram_status(self) -> VRAMBudgetStatus:
        """Retrieve real-time VRAM allocation and task queue telemetry."""
        with self._lock:
            queued = sum(1 for t in self._tasks.values() if t.status in (TaskStatus.PENDING, TaskStatus.AUCTIONING))
            running = sum(1 for t in self._tasks.values() if t.status in (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS))

            return VRAMBudgetStatus(
                total_vram_budget_mb=self.total_vram_budget_mb,
                allocated_vram_mb=self.allocated_vram_mb,
                available_vram_mb=self.available_vram_mb,
                active_agents_count=len(self._allocations),
                allocations_by_agent=dict(self._allocations),
                queued_tasks_count=queued,
                running_tasks_count=running,
                is_guardian_halted=guardian.is_halted,
            )

    def get_task(self, task_id: str) -> Optional[RefactorTask]:
        with self._lock:
            return self._tasks.get(task_id)

    def list_tasks(self) -> List[RefactorTask]:
        with self._lock:
            return list(self._tasks.values())


# Global singleton instance
task_auction_governor = TaskAuctionGovernor()
