"""
Phenom Multi-Agent Swarm Consensus Quorum & Task Auction Tools (Milestone 53 Phase 2).
Requirements: SWARM-02.1, SWARM-02.2, SWARM-02.3

Registers:
- submit_and_auction_refactor_task (Tier 1)
- inspect_swarm_auction_and_vram (Tier 0)
- submit_refactor_proposal_and_vote (Tier 1)
- resolve_consensus_quorum (Tier 0)
- operator_resolve_quorum (Tier 1)
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import (
    AgentRole,
    TaskPriority,
    VoteType,
)
from services.backend.swarm.consensus_quorum_engine import consensus_quorum_engine
from services.backend.swarm.task_auction_governor import task_auction_governor


# =========================================================================
# Args Schemas
# =========================================================================

class SubmitAndAuctionTaskArgs(BaseModel):
    title: str = Field(description="Summary title of the refactoring task")
    description: str = Field(description="Detailed instructions and acceptance criteria")
    role_required: AgentRole = Field(default=AgentRole.CODER, description="Target agent role required")
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM, description="Task urgency level")
    target_files: Optional[List[str]] = Field(default=None, description="Files targeted for refactoring")
    estimated_vram_mb: int = Field(default=1024, ge=256, le=5632, description="Estimated VRAM requirement (MB)")
    enclave_id: Optional[str] = Field(default=None, description="Associated git worktree enclave ID")


class InspectSwarmAuctionAndVRAMArgs(BaseModel):
    pass


class SubmitRefactorProposalAndVoteArgs(BaseModel):
    proposal_id: Optional[str] = Field(default=None, description="Existing proposal ID to vote on, or omit to create new proposal")
    task_id: Optional[str] = Field(default=None, description="Task ID associated with new proposal")
    enclave_id: Optional[str] = Field(default=None, description="Worktree enclave ID associated with new proposal")
    proposer_agent_id: Optional[str] = Field(default=None, description="Agent ID submitting proposal or vote")
    title: Optional[str] = Field(default=None, description="Title of new proposal")
    diff_summary: Optional[str] = Field(default=None, description="Summary of AST refactor changes or diff")
    target_files: Optional[List[str]] = Field(default=None, description="Files modified in proposal")
    debate_timeout_sec: Optional[float] = Field(default=60.0, description="Debate duration in seconds")
    # Voting parameters
    vote_agent_id: Optional[str] = Field(default=None, description="Agent ID casting a vote")
    vote_role: Optional[AgentRole] = Field(default=None, description="Role of the voting agent")
    vote: Optional[VoteType] = Field(default=None, description="Vote verdict: APPROVE, REJECT, ABSTAIN")
    rationale: Optional[str] = Field(default="", description="Technical rationale for vote")


class ResolveConsensusQuorumArgs(BaseModel):
    proposal_id: str = Field(description="Unique proposal ID to evaluate")
    force_finalize: bool = Field(default=False, description="Whether to trigger immediate deadlock evaluation")


class OperatorResolveQuorumArgs(BaseModel):
    proposal_id: str = Field(description="Unique proposal ID to override")
    approve: bool = Field(description="Operator verdict: True for APPROVE, False for VETO")
    reason: str = Field(default="Human operator decisive verdict", description="Operator justification")


# =========================================================================
# Tool Registrations
# =========================================================================

@registry.register(
    name="submit_and_auction_refactor_task",
    tier=1,
    description="Submits a refactor task and auctions it across local subagents within RTX 3050 5.5GB VRAM limits.",
    args_schema=SubmitAndAuctionTaskArgs,
    preview_fn=lambda a: f"Submit and auction refactor task '{a.get('title', 'Refactor Task')}' (VRAM: {a.get('estimated_vram_mb', 1024)} MB)"
)
def submit_and_auction_refactor_task(
    title: str,
    description: str,
    role_required: AgentRole = AgentRole.CODER,
    priority: TaskPriority = TaskPriority.MEDIUM,
    target_files: Optional[List[str]] = None,
    estimated_vram_mb: int = 1024,
    enclave_id: Optional[str] = None,
) -> Dict[str, Any]:
    task = task_auction_governor.submit_task(
        title=title,
        description=description,
        role_required=role_required,
        priority=priority,
        target_files=target_files,
        estimated_vram_mb=estimated_vram_mb,
        enclave_id=enclave_id,
    )
    assigned_task = task_auction_governor.auction_task(task.task_id)
    vram_status = task_auction_governor.get_vram_status()

    return {
        "success": True,
        "task_id": task.task_id,
        "status": assigned_task.status.value if assigned_task else "PENDING_VRAM_QUEUE",
        "assigned_agent_id": assigned_task.assigned_agent_id if assigned_task else None,
        "allocated_vram_mb": vram_status.allocated_vram_mb,
        "available_vram_mb": vram_status.available_vram_mb,
    }


@registry.register(
    name="inspect_swarm_auction_and_vram",
    tier=0,
    description="Inspects real-time VRAM allocation against 5.5GB ceiling, active task queue, and consensus proposals.",
    args_schema=InspectSwarmAuctionAndVRAMArgs,
    preview_fn=lambda a: "Inspect Swarm task auctions, VRAM budget status, and consensus proposals"
)
def inspect_swarm_auction_and_vram() -> Dict[str, Any]:
    vram_status = task_auction_governor.get_vram_status()
    tasks = task_auction_governor.list_tasks()
    proposals = consensus_quorum_engine.list_proposals()

    return {
        "vram_status": vram_status.model_dump(),
        "total_tasks": len(tasks),
        "tasks": [t.model_dump() for t in tasks],
        "total_proposals": len(proposals),
        "proposals": [p.model_dump() for p in proposals],
    }


@registry.register(
    name="submit_refactor_proposal_and_vote",
    tier=1,
    description="Submits a refactoring proposal to the quorum or casts a CRDT consensus vote.",
    args_schema=SubmitRefactorProposalAndVoteArgs,
    preview_fn=lambda a: f"Submit refactor proposal or cast quorum vote on '{a.get('proposal_id') or a.get('title', 'New Proposal')}'"
)
def submit_refactor_proposal_and_vote(
    proposal_id: Optional[str] = None,
    task_id: Optional[str] = None,
    enclave_id: Optional[str] = None,
    proposer_agent_id: Optional[str] = None,
    title: Optional[str] = None,
    diff_summary: Optional[str] = None,
    target_files: Optional[List[str]] = None,
    debate_timeout_sec: Optional[float] = 60.0,
    vote_agent_id: Optional[str] = None,
    vote_role: Optional[AgentRole] = None,
    vote: Optional[VoteType] = None,
    rationale: Optional[str] = "",
) -> Dict[str, Any]:
    target_prop_id = proposal_id

    # Create proposal if none provided
    if not target_prop_id:
        prop = consensus_quorum_engine.create_proposal(
            task_id=task_id or "tsk_unknown",
            enclave_id=enclave_id or "enc_unknown",
            proposer_agent_id=proposer_agent_id or "agent_proposer",
            title=title or "AST Refactor Proposal",
            diff_summary=diff_summary or "AST Refactoring modifications",
            target_files=target_files or [],
            debate_timeout_sec=debate_timeout_sec,
        )
        target_prop_id = prop.proposal_id

    # If vote details provided, register vote
    vote_result = None
    if vote and vote_agent_id and vote_role:
        vote_obj = consensus_quorum_engine.cast_vote(
            proposal_id=target_prop_id,
            agent_id=vote_agent_id,
            role=vote_role,
            vote=vote,
            rationale=rationale or "",
        )
        vote_result = vote_obj.model_dump()

    eval_result = consensus_quorum_engine.evaluate_quorum(target_prop_id)
    proposal = consensus_quorum_engine.get_proposal(target_prop_id)

    return {
        "success": True,
        "proposal_id": target_prop_id,
        "status": eval_result.status.value,
        "approval_ratio": eval_result.approval_ratio,
        "consensus_reached": eval_result.consensus_reached,
        "vote_registered": vote_result,
        "total_votes": len(proposal.votes) if proposal else 0,
        "reason": eval_result.reason,
    }


@registry.register(
    name="resolve_consensus_quorum",
    tier=0,
    description="Evaluates a refactoring proposal against the >= 67% consensus threshold and checks for deadlocks.",
    args_schema=ResolveConsensusQuorumArgs,
    preview_fn=lambda a: f"Resolve consensus quorum for proposal '{a.get('proposal_id')}'"
)
def resolve_consensus_quorum(
    proposal_id: str,
    force_finalize: bool = False,
) -> Dict[str, Any]:
    result = consensus_quorum_engine.evaluate_quorum(
        proposal_id=proposal_id,
        force_finalize=force_finalize,
    )
    return {
        "success": True,
        "result": result.model_dump(),
    }


@registry.register(
    name="operator_resolve_quorum",
    tier=1,
    description="Operator override to decisively approve or veto a deadlocked refactor proposal.",
    args_schema=OperatorResolveQuorumArgs,
    preview_fn=lambda a: f"Operator {'APPROVE' if a.get('approve') else 'VETO'} override for proposal '{a.get('proposal_id')}'"
)
def operator_resolve_quorum(
    proposal_id: str,
    approve: bool,
    reason: str = "Human operator decisive verdict",
) -> Dict[str, Any]:
    result = consensus_quorum_engine.operator_override(
        proposal_id=proposal_id,
        approve=approve,
        reason=reason,
    )
    return {
        "success": True,
        "result": result.model_dump(),
    }
