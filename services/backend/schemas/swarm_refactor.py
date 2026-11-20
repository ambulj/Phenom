"""
Pydantic schemas for Multi-Agent Local Swarm & Codebase Refactoring Co-Pilot (Milestone 53).
Requirements: SWARM-01.1, SWARM-01.2, SWARM-01.3, SWARM-02.1, SWARM-02.2, SWARM-02.3
"""

from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class WorktreeState(str, Enum):
    """Lifecycle states of an isolated git worktree enclave."""
    INITIALIZING = "INITIALIZING"
    ACTIVE = "ACTIVE"
    SYNCING = "SYNCING"
    PRUNING = "PRUNING"
    TEARDOWN = "TEARDOWN"
    ORPHAN_DETECTED = "ORPHAN_DETECTED"


class AgentRole(str, Enum):
    """Specialized roles for subagents operating within the refactoring swarm."""
    ARCHITECT = "ARCHITECT"
    CODER = "CODER"
    REVIEWER = "REVIEWER"
    TESTER = "TESTER"


class WorktreeEnclave(BaseModel):
    """Metadata model representing an isolated ephemeral git worktree enclave."""
    enclave_id: str = Field(default_factory=lambda: f"enc_{uuid.uuid4().hex[:8]}")
    agent_id: str = Field(default_factory=lambda: f"agent_{uuid.uuid4().hex[:6]}")
    role: AgentRole = Field(default=AgentRole.CODER)
    worktree_path: str = Field(description="Absolute file system path to the worktree directory")
    branch_name: str = Field(description="Ephemeral git branch name assigned to the enclave")
    base_commit: str = Field(description="Base commit SHA from which the branch diverged")
    created_at: float = Field(default_factory=time.time)
    creation_latency_ms: float = Field(default=0.0, ge=0.0, description="Measured provisioning time (<500ms)")
    state: WorktreeState = Field(default=WorktreeState.ACTIVE)
    is_sandboxed: bool = Field(default=True, description="Enforces path containment within worktree boundary")


class WorktreeStatus(BaseModel):
    """Operational telemetry and resource tracking for git worktrees."""
    is_active: bool = True
    total_active_enclaves: int = 0
    enclaves: List[WorktreeEnclave] = Field(default_factory=list)
    average_creation_latency_ms: float = 0.0
    total_disk_usage_mb: float = 0.0
    orphans_detected: int = 0
    is_guardian_halted: bool = False


class WorktreePruneResult(BaseModel):
    """Structured outcome for worktree recycling and teardown."""
    enclave_id: str
    worktree_path: str
    branch_name: str
    branch_deleted: bool = False
    directory_removed: bool = False
    git_pruned: bool = False
    elapsed_ms: float = 0.0
    reclaimed_bytes: int = 0
    success: bool = True


# =========================================================================
# Phase 53-02: Task Auction Governor & Consensus Quorum Schemas
# =========================================================================

class TaskPriority(str, Enum):
    """Priority level for refactoring subtasks."""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class TaskStatus(str, Enum):
    """Lifecycle statuses for auctioned refactoring tasks."""
    PENDING = "PENDING"
    AUCTIONING = "AUCTIONING"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskBid(BaseModel):
    """Bid submitted by a subagent for an auctioned refactoring task."""
    bid_id: str = Field(default_factory=lambda: f"bid_{uuid.uuid4().hex[:8]}")
    task_id: str
    agent_id: str
    role: AgentRole
    model_name: str = "phenom-jarvis:latest"
    estimated_vram_mb: int = Field(default=1024, ge=256, le=5632, description="Estimated VRAM consumption in MB")
    score: float = Field(default=1.0, ge=0.0, description="Auction suitability score (higher is better)")
    timestamp: float = Field(default_factory=time.time)


class RefactorTask(BaseModel):
    """Refactoring task submitted to the auction governor."""
    task_id: str = Field(default_factory=lambda: f"tsk_{uuid.uuid4().hex[:8]}")
    title: str
    description: str
    role_required: AgentRole = AgentRole.CODER
    priority: TaskPriority = TaskPriority.MEDIUM
    target_files: List[str] = Field(default_factory=list)
    estimated_vram_mb: int = Field(default=1024, ge=256, le=5632)
    assigned_agent_id: Optional[str] = None
    enclave_id: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
    bids: List[TaskBid] = Field(default_factory=list)


class VRAMBudgetStatus(BaseModel):
    """Real-time monitoring of VRAM allocation against RTX 3050 5.5 GB hardware ceiling."""
    total_vram_budget_mb: int = 5632  # 5.5 GB in MB
    allocated_vram_mb: int = 0
    available_vram_mb: int = 5632
    active_agents_count: int = 0
    allocations_by_agent: Dict[str, int] = Field(default_factory=dict)
    queued_tasks_count: int = 0
    running_tasks_count: int = 0
    is_guardian_halted: bool = False


class VoteType(str, Enum):
    """Vote options for refactoring consensus quorums."""
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    ABSTAIN = "ABSTAIN"


class ConsensusStatus(str, Enum):
    """Lifecycle statuses of a refactoring proposal debate."""
    DRAFT = "DRAFT"
    DEBATING = "DEBATING"
    CONSENSUS_REACHED = "CONSENSUS_REACHED"
    REJECTED = "REJECTED"
    DEADLOCKED = "DEADLOCKED"
    ESCALATED_TO_OPERATOR = "ESCALATED_TO_OPERATOR"


class ConsensusVote(BaseModel):
    """CRDT-based vote record with monotonic logical timestamp."""
    vote_id: str = Field(default_factory=lambda: f"vot_{uuid.uuid4().hex[:8]}")
    proposal_id: str
    agent_id: str
    role: AgentRole
    vote: VoteType
    weight: float = Field(default=1.0, ge=0.0)
    rationale: str = ""
    timestamp: float = Field(default_factory=time.time)
    logical_clock: int = Field(default=1, ge=1, description="Lamport logical clock for CRDT LWW ordering")


class RefactorProposal(BaseModel):
    """Refactoring proposal evaluated across the multi-agent consensus quorum."""
    proposal_id: str = Field(default_factory=lambda: f"prop_{uuid.uuid4().hex[:8]}")
    task_id: str
    enclave_id: str
    proposer_agent_id: str
    title: str
    diff_summary: str
    target_files: List[str] = Field(default_factory=list)
    status: ConsensusStatus = ConsensusStatus.DEBATING
    created_at: float = Field(default_factory=time.time)
    debate_deadline: float = Field(default_factory=lambda: time.time() + 60.0)
    votes: Dict[str, ConsensusVote] = Field(default_factory=dict, description="Keyed by agent_id for CRDT LWW map")
    approval_weight: float = 0.0
    rejection_weight: float = 0.0
    total_effective_weight: float = 0.0
    approval_ratio: float = 0.0
    consensus_reached: bool = False
    escalated: bool = False
    operator_decision: Optional[str] = None
    resolution_reason: Optional[str] = None


class ConsensusQuorumResult(BaseModel):
    """Structured evaluation report for proposal consensus resolution."""
    proposal_id: str
    status: ConsensusStatus
    approval_ratio: float
    consensus_reached: bool
    escalated: bool
    reason: str
    votes_cast: int
    total_effective_weight: float


# =========================================================================
# Phase 53-03: AST-Level Refactoring & Semantic Code Transformer Schemas
# =========================================================================

class ASTTransformType(str, Enum):
    """Supported semantic AST code transformation categories."""
    PRUNE_UNUSED_IMPORTS = "PRUNE_UNUSED_IMPORTS"
    INJECT_TYPE_ANNOTATIONS = "INJECT_TYPE_ANNOTATIONS"
    MIGRATE_METHOD_SIGNATURE = "MIGRATE_METHOD_SIGNATURE"


class ASTMutationEntry(BaseModel):
    """Granular AST node modification entry."""
    mutation_type: str = Field(description="Type of mutation, e.g., PRUNED_IMPORT, INJECTED_ANNOTATION")
    target_node: str = Field(description="Node name or identifier mutated")
    line_number: Optional[int] = Field(default=None, description="Original line number of mutation")
    details: str = Field(default="", description="Human-readable description of AST mutation")


class ASTSafetyReport(BaseModel):
    """Semantic AST validation audit outcome."""
    is_safe: bool = True
    syntax_valid: bool = True
    circular_dependencies_detected: bool = False
    undefined_names_count: int = 0
    undefined_names: List[str] = Field(default_factory=list)
    violations: List[str] = Field(default_factory=list)
    diagnostics: Optional[str] = None


class ASTTransformResult(BaseModel):
    """Outcome of an AST code transformation operation."""
    success: bool = True
    file_path: Optional[str] = None
    original_code: str
    transformed_code: str
    diff_unified: str = Field(default="", description="Unified text diff of transformation")
    mutations: List[ASTMutationEntry] = Field(default_factory=list)
    mutations_count: int = 0
    safety_report: ASTSafetyReport = Field(default_factory=ASTSafetyReport)
    elapsed_ms: float = 0.0
    error_message: Optional[str] = None


# =========================================================================
# Phase 53-04: Automated Regression Suite & Test Runner Schemas
# =========================================================================

class SyntheticTestCase(BaseModel):
    """Individual synthesized test case exercising a specific AST function."""
    test_name: str
    target_function: str
    description: str = ""
    test_code: str
    expected_branch_coverage: float = Field(default=85.0, ge=0.0, le=100.0)
    is_async: bool = False


class TestSynthesisResult(BaseModel):
    """Report generated by the autonomous test synthesizer."""
    target_file: str
    test_file_path: Optional[str] = None
    generated_code: str
    test_cases: List[SyntheticTestCase] = Field(default_factory=list)
    total_tests_generated: int = 0
    estimated_branch_coverage: float = Field(default=85.0, ge=0.0, le=100.0)
    elapsed_ms: float = 0.0


class WorktreeTestRunResult(BaseModel):
    """Structured report of test execution inside an ephemeral worktree enclave."""
    enclave_id: str
    worktree_path: str
    test_target: str
    success: bool = True
    exit_code: int = 0
    passed_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    duration_seconds: float = 0.0
    estimated_coverage: float = Field(default=85.0, ge=0.0, le=100.0)
    stdout: str = ""
    stderr: str = ""
    error_summary: Optional[str] = None
    rollback_triggered: bool = False
    rollback_success: bool = False
    base_commit: Optional[str] = None


