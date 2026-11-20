"""
Unit and Integration Tests for Multi-Agent Consensus Quorum & Task Auction Engine.
Milestone 53: Project MULTI-AGENT LOCAL SWARM & CODEBASE REFACTORING CO-PILOT
Phase 53-02: SWARM-02.1, SWARM-02.2, SWARM-02.3
"""

import time
import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import (
    AgentRole,
    ConsensusStatus,
    TaskPriority,
    TaskStatus,
    VoteType,
)
from services.backend.swarm.consensus_quorum_engine import (
    CONSENSUS_THRESHOLD,
    ConsensusQuorumEngine,
    consensus_quorum_engine,
)
from services.backend.swarm.task_auction_governor import (
    MAX_VRAM_BUDGET_MB,
    TaskAuctionGovernor,
    task_auction_governor,
)
from services.backend.tools.swarm_refactor_consensus_tools import (
    inspect_swarm_auction_and_vram,
    operator_resolve_quorum,
    resolve_consensus_quorum,
    submit_and_auction_refactor_task,
    submit_refactor_proposal_and_vote,
)


@pytest.fixture(autouse=True)
def clean_guardian_and_state():
    """Ensure Guardian kill switch is resumed before each test."""
    guardian.resume()
    task_auction_governor.emergency_halt()
    consensus_quorum_engine.emergency_halt()
    yield
    guardian.resume()


# =========================================================================
# 1. SWARM-02.1: VRAM Budget Ceiling & Task Auction Allocation
# =========================================================================

def test_vram_budget_bounds_and_auction_allocation():
    governor = TaskAuctionGovernor(total_vram_budget_mb=5632)

    # 1. Reject task exceeding total hardware budget
    with pytest.raises(ValueError, match="exceeds maximum hardware budget"):
        governor.submit_task(
            title="Over-budget task",
            description="Demands 6000 MB VRAM",
            estimated_vram_mb=6000,
        )

    # 2. Submit and auction two tasks fitting within 5.5GB
    t1 = governor.submit_task(
        title="Refactor Models",
        description="Pydantic models overhaul",
        role_required=AgentRole.CODER,
        priority=TaskPriority.HIGH,
        estimated_vram_mb=2048,
    )
    assigned_t1 = governor.auction_task(t1.task_id)
    assert assigned_t1 is not None
    assert assigned_t1.status == TaskStatus.ASSIGNED
    assert governor.allocated_vram_mb == 2048
    assert governor.available_vram_mb == 3584

    t2 = governor.submit_task(
        title="Security Audit",
        description="Review AST transforms",
        role_required=AgentRole.REVIEWER,
        priority=TaskPriority.HIGH,
        estimated_vram_mb=2048,
    )
    assigned_t2 = governor.auction_task(t2.task_id)
    assert assigned_t2 is not None
    assert assigned_t2.status == TaskStatus.ASSIGNED
    assert governor.allocated_vram_mb == 4096
    assert governor.available_vram_mb == 1536

    # 3. Third task requiring 2048 MB cannot fit (available is 1536 MB)
    t3 = governor.submit_task(
        title="Full E2E Test Suite",
        description="Comprehensive integration suite",
        role_required=AgentRole.TESTER,
        priority=TaskPriority.CRITICAL,
        estimated_vram_mb=2048,
    )
    assigned_t3 = governor.auction_task(t3.task_id)
    assert assigned_t3 is None  # Deferred to queue
    assert t3.status == TaskStatus.PENDING
    assert governor.allocated_vram_mb == 4096  # Still bounded

    # 4. Completing t1 reclaims 2048 MB and automatically auctions queued t3
    governor.complete_task(t1.task_id, success=True)
    assert t1.status == TaskStatus.COMPLETED
    # t3 should now have been processed from queue
    t3_updated = governor.get_task(t3.task_id)
    assert t3_updated.status == TaskStatus.ASSIGNED
    assert governor.allocated_vram_mb == 4096  # t2 (2048) + t3 (2048)


# =========================================================================
# 2. SWARM-02.2: Multi-Agent Weighted Consensus Quorum (>= 67%)
# =========================================================================

def test_multi_agent_weighted_consensus_quorum():
    engine = ConsensusQuorumEngine(default_debate_timeout_sec=30.0)

    proposal = engine.create_proposal(
        task_id="tsk_001",
        enclave_id="enc_001",
        proposer_agent_id="agent_coder_01",
        title="Inject Strict Pydantic Types",
        diff_summary="+ class ModelRefactor: ...",
    )
    prop_id = proposal.proposal_id

    # Coder votes APPROVE (weight: 1.0) -> total: 1.0, 100%
    engine.cast_vote(prop_id, "agent_coder_01", AgentRole.CODER, VoteType.APPROVE)
    res1 = engine.evaluate_quorum(prop_id)
    assert res1.approval_ratio == 1.0
    assert res1.status == ConsensusStatus.CONSENSUS_REACHED

    # Reset with multi-agent debate
    prop2 = engine.create_proposal(
        task_id="tsk_002",
        enclave_id="enc_002",
        proposer_agent_id="agent_coder_02",
        title="Prune Legacy Imports",
        diff_summary="- import old_module",
    )
    p2_id = prop2.proposal_id

    # Coder votes APPROVE (weight: 1.0)
    engine.cast_vote(p2_id, "agent_coder_02", AgentRole.CODER, VoteType.APPROVE)
    # Reviewer votes REJECT (weight: 1.5)
    # Total effective = 2.5. Approval = 1.0 / 2.5 = 40.0% < 67%
    engine.cast_vote(p2_id, "agent_reviewer_01", AgentRole.REVIEWER, VoteType.REJECT)
    res2 = engine.evaluate_quorum(p2_id)
    assert res2.approval_ratio == 0.4
    assert res2.status == ConsensusStatus.DEBATING
    assert not res2.consensus_reached

    # Tester votes APPROVE (weight: 1.5)
    # Total effective = 1.0 (Coder) + 1.5 (Reviewer) + 1.5 (Tester) = 4.0
    # Approval = (1.0 + 1.5) / 4.0 = 2.5 / 4.0 = 62.5% < 67%
    engine.cast_vote(p2_id, "agent_tester_01", AgentRole.TESTER, VoteType.APPROVE)
    res3 = engine.evaluate_quorum(p2_id)
    assert res3.approval_ratio == 0.625
    assert not res3.consensus_reached

    # Architect votes APPROVE (weight: 1.2)
    # Total effective = 4.0 + 1.2 = 5.2
    # Approval = (2.5 + 1.2) / 5.2 = 3.7 / 5.2 = 71.15% >= 67% (Threshold reached!)
    engine.cast_vote(p2_id, "agent_architect_01", AgentRole.ARCHITECT, VoteType.APPROVE)
    res4 = engine.evaluate_quorum(p2_id)
    assert res4.approval_ratio >= CONSENSUS_THRESHOLD
    assert res4.status == ConsensusStatus.CONSENSUS_REACHED
    assert res4.consensus_reached is True


# =========================================================================
# 3. SWARM-02.3: Deadlock Detection, Timeout Escalation & Operator Override
# =========================================================================

def test_deadlock_detection_and_operator_override():
    engine = ConsensusQuorumEngine(default_debate_timeout_sec=0.1)  # 100ms timeout

    proposal = engine.create_proposal(
        task_id="tsk_deadlock",
        enclave_id="enc_deadlock",
        proposer_agent_id="agent_coder_01",
        title="Refactor Global State",
        diff_summary="+ global_state.swap()",
        debate_timeout_sec=0.1,
    )
    prop_id = proposal.proposal_id

    # Split vote: Architect approves (1.2), Reviewer rejects (1.5) -> approval ~44.4%
    engine.cast_vote(prop_id, "agent_arch", AgentRole.ARCHITECT, VoteType.APPROVE)
    engine.cast_vote(prop_id, "agent_rev", AgentRole.REVIEWER, VoteType.REJECT)

    # Wait for timeout to expire
    time.sleep(0.15)

    # Quorum evaluation should detect timeout and escalate to operator
    result = engine.evaluate_quorum(prop_id)
    assert result.status == ConsensusStatus.ESCALATED_TO_OPERATOR
    assert result.escalated is True
    assert "timeout expired" in result.reason.lower() or "deadlock" in result.reason.lower()

    # Operator Decisive Override (SWARM-02.3 fallback)
    override_res = engine.operator_override(
        proposal_id=prop_id,
        approve=True,
        reason="Human operator validated architectural safety",
    )
    assert override_res.status == ConsensusStatus.CONSENSUS_REACHED
    assert override_res.consensus_reached is True
    assert override_res.escalated is False

    prop_obj = engine.get_proposal(prop_id)
    assert prop_obj.operator_decision == "APPROVED"


# =========================================================================
# 4. CRDT Vote Monotonicity & Idempotency
# =========================================================================

def test_crdt_vote_monotonicity_and_idempotency():
    engine = ConsensusQuorumEngine()
    prop = engine.create_proposal(
        task_id="tsk_crdt",
        enclave_id="enc_crdt",
        proposer_agent_id="agent_tester",
        title="CRDT Vote Test",
        diff_summary="Diff",
    )
    pid = prop.proposal_id

    # 1. Initial vote with clock=2: REJECT
    v1 = engine.cast_vote(pid, "agent_tester", AgentRole.TESTER, VoteType.REJECT, logical_clock=2)
    assert v1.vote == VoteType.REJECT
    assert v1.logical_clock == 2

    # 2. Out-of-order stale vote with clock=1 should be ignored (or retained as identical)
    v_stale = engine.cast_vote(pid, "agent_tester", AgentRole.TESTER, VoteType.APPROVE, logical_clock=1)
    assert v_stale.vote == VoteType.REJECT  # Kept clock=2 vote

    # 3. Newer vote with clock=3: APPROVE
    v2 = engine.cast_vote(pid, "agent_tester", AgentRole.TESTER, VoteType.APPROVE, logical_clock=3)
    assert v2.vote == VoteType.APPROVE
    assert v2.logical_clock == 3

    # Verify CRDT state contains exactly 1 converged vote for this agent
    p_state = engine.get_proposal(pid)
    assert len(p_state.votes) == 1
    assert p_state.votes["agent_tester"].vote == VoteType.APPROVE


# =========================================================================
# 5. Guardian Kill Switch SLA Benchmark (<25ms)
# =========================================================================

def test_guardian_kill_switch_emergency_halt_benchmark():
    latencies = []

    for _ in range(50):
        # Setup active auction and proposal
        governor = TaskAuctionGovernor(total_vram_budget_mb=5632)
        engine = ConsensusQuorumEngine()

        t = governor.submit_task("Active Task", "In progress", estimated_vram_mb=2048)
        governor.auction_task(t.task_id)
        prop = engine.create_proposal("tsk_sla", "enc_sla", "agent_1", "Diff", "...")

        assert governor.allocated_vram_mb == 2048
        assert prop.status == ConsensusStatus.DEBATING

        # Trigger emergency halt and measure SLA
        t0 = time.perf_counter()
        governor.emergency_halt()
        engine.emergency_halt()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(elapsed_ms)

        # Assert post-halt guarantees
        assert governor.allocated_vram_mb == 0
        assert prop.status == ConsensusStatus.DEADLOCKED

    max_latency = max(latencies)
    mean_latency = sum(latencies) / len(latencies)
    assert max_latency < 25.0, f"Guardian emergency stop max latency {max_latency:.3f}ms exceeded 25ms SLA"
    assert mean_latency < 5.0, f"Guardian emergency stop mean latency {mean_latency:.3f}ms too high"


# =========================================================================
# 6. Safety-Wrapped Tools Registration & Execution
# =========================================================================

def test_registered_swarm_refactor_consensus_tools():
    # 1. Assert tools exist in safety registry
    assert registry.get("submit_and_auction_refactor_task") is not None
    assert registry.get("inspect_swarm_auction_and_vram") is not None
    assert registry.get("submit_refactor_proposal_and_vote") is not None
    assert registry.get("resolve_consensus_quorum") is not None
    assert registry.get("operator_resolve_quorum") is not None

    # Assert Tiers
    assert registry.get("submit_and_auction_refactor_task").tier == 1
    assert registry.get("inspect_swarm_auction_and_vram").tier == 0
    assert registry.get("submit_refactor_proposal_and_vote").tier == 1
    assert registry.get("resolve_consensus_quorum").tier == 0
    assert registry.get("operator_resolve_quorum").tier == 1

    # 2. Test Tool Execution: Submit & Auction
    auction_res = submit_and_auction_refactor_task(
        title="AST Type Annotator",
        description="Inject return annotations into backend routers",
        role_required=AgentRole.CODER,
        priority=TaskPriority.HIGH,
        estimated_vram_mb=1024,
    )
    assert auction_res["success"] is True
    assert auction_res["status"] == "ASSIGNED"
    assert auction_res["allocated_vram_mb"] == 1024

    # 3. Test Tool Execution: Telemetry
    telemetry = inspect_swarm_auction_and_vram()
    assert telemetry["vram_status"]["allocated_vram_mb"] == 1024
    assert telemetry["total_tasks"] >= 1

    # 4. Test Tool Execution: Proposal & Voting
    vote_res = submit_refactor_proposal_and_vote(
        title="Router Types",
        diff_summary="+ -> Dict[str, Any]:",
        vote_agent_id="agent_rev_tool",
        vote_role=AgentRole.REVIEWER,
        vote=VoteType.APPROVE,
        rationale="Types conform to Pydantic v2",
    )
    assert vote_res["success"] is True
    assert vote_res["vote_registered"] is not None
    prop_id = vote_res["proposal_id"]

    # 5. Test Tool Execution: Quorum Resolution
    quorum_res = resolve_consensus_quorum(proposal_id=prop_id)
    assert quorum_res["success"] is True
    assert "result" in quorum_res

    # 6. Test Tool Execution: Operator Override
    override_res = operator_resolve_quorum(
        proposal_id=prop_id,
        approve=True,
        reason="Operator approved AST types",
    )
    assert override_res["success"] is True
    assert override_res["result"]["consensus_reached"] is True
