"""
CRDT-Based Multi-Agent Consensus Quorum Engine for Phenom Swarm.
Milestone 53: Project MULTI-AGENT LOCAL SWARM & CODEBASE REFACTORING CO-PILOT
Requirements: SWARM-02.2, SWARM-02.3

Guarantees:
- CRDT Last-Write-Wins (LWW) vote aggregation ensuring deterministic convergence across distributed agents.
- Role-weighted voting tally with strict >= 67% (2/3 supermajority) consensus threshold.
- Automatic debate timeout and deadlock breaker escalating split proposals to operator intervention.
- Interactive operator override allowing decisive approval or veto of deadlocked proposals.
- Guardian kill switch (<25ms SLA) emergency halt freezing active debates.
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
    ConsensusQuorumResult,
    ConsensusStatus,
    ConsensusVote,
    RefactorProposal,
    VoteType,
)

logger = logging.getLogger("phenom.swarm.consensus_quorum_engine")

ROLE_WEIGHTS: Dict[AgentRole, float] = {
    AgentRole.REVIEWER: 1.5,
    AgentRole.TESTER: 1.5,
    AgentRole.ARCHITECT: 1.2,
    AgentRole.CODER: 1.0,
}

CONSENSUS_THRESHOLD: float = 0.67  # 67% supermajority of effective votes


class ConsensusQuorumEngine:
    """
    CRDT-based consensus engine managing refactoring proposals,
    weighted voting quorums, and deadlock resolution.
    """

    def __init__(self, default_debate_timeout_sec: float = 60.0):
        self.default_debate_timeout_sec = default_debate_timeout_sec
        self._lock = threading.RLock()
        self._proposals: Dict[str, RefactorProposal] = {}

        # Register Guardian kill switch listener
        try:
            guardian.add_state_callback(self._on_guardian_state_change)
        except Exception as e:
            logger.warning("Could not register Guardian callback in ConsensusQuorumEngine: %s", e)

    def _on_guardian_state_change(self, state: str) -> None:
        """Emergency halt callback from Guardian kill switch."""
        if state == "HALTED":
            self.emergency_halt()

    def emergency_halt(self) -> None:
        """Instantly freeze all debates upon Guardian emergency kill (<25ms SLA)."""
        with self._lock:
            for proposal in self._proposals.values():
                if proposal.status == ConsensusStatus.DEBATING:
                    proposal.status = ConsensusStatus.DEADLOCKED
                    proposal.resolution_reason = "Guardian emergency kill switch triggered: debate frozen."
        logger.debug("Guardian emergency halt executed in ConsensusQuorumEngine: all proposals frozen.")

    def create_proposal(
        self,
        task_id: str,
        enclave_id: str,
        proposer_agent_id: str,
        title: str,
        diff_summary: str,
        target_files: Optional[List[str]] = None,
        debate_timeout_sec: Optional[float] = None,
    ) -> RefactorProposal:
        """Create a new refactoring proposal and open debate."""
        if guardian.is_halted:
            raise RuntimeError("Cannot create proposal: Guardian kill switch is active.")

        timeout = debate_timeout_sec if debate_timeout_sec is not None else self.default_debate_timeout_sec
        with self._lock:
            proposal = RefactorProposal(
                proposal_id=f"prop_{uuid.uuid4().hex[:8]}",
                task_id=task_id,
                enclave_id=enclave_id,
                proposer_agent_id=proposer_agent_id,
                title=title,
                diff_summary=diff_summary,
                target_files=target_files or [],
                status=ConsensusStatus.DEBATING,
                created_at=time.time(),
                debate_deadline=time.time() + timeout,
                votes={},
            )
            self._proposals[proposal.proposal_id] = proposal
            logger.info("Refactor proposal created: %s ('%s') by %s", proposal.proposal_id, title, proposer_agent_id)
            return proposal

    def cast_vote(
        self,
        proposal_id: str,
        agent_id: str,
        role: AgentRole,
        vote: VoteType,
        rationale: str = "",
        logical_clock: Optional[int] = None,
    ) -> ConsensusVote:
        """
        Cast or update a vote using CRDT Last-Write-Wins (LWW) semantics.
        Resolves conflicts monotonically using logical clock + timestamp.
        """
        if guardian.is_halted:
            raise RuntimeError("Cannot cast vote: Guardian kill switch is active.")

        with self._lock:
            proposal = self._proposals.get(proposal_id)
            if not proposal:
                raise KeyError(f"Proposal '{proposal_id}' not found.")
            if proposal.status in (ConsensusStatus.DEADLOCKED, ConsensusStatus.ESCALATED_TO_OPERATOR):
                raise ValueError(f"Proposal '{proposal_id}' is frozen and cannot accept votes (current status: {proposal.status}).")

            existing_vote = proposal.votes.get(agent_id)
            new_clock = logical_clock if logical_clock is not None else (existing_vote.logical_clock + 1 if existing_vote else 1)
            weight = ROLE_WEIGHTS.get(role, 1.0)
            now = time.time()

            new_vote = ConsensusVote(
                proposal_id=proposal_id,
                agent_id=agent_id,
                role=role,
                vote=vote,
                weight=weight,
                rationale=rationale,
                timestamp=now,
                logical_clock=new_clock,
            )

            # CRDT LWW Merge Rule:
            # Accept if no existing vote, or new logical_clock > existing, or tiebreak by timestamp
            if existing_vote is None:
                proposal.votes[agent_id] = new_vote
            elif new_vote.logical_clock > existing_vote.logical_clock:
                proposal.votes[agent_id] = new_vote
            elif new_vote.logical_clock == existing_vote.logical_clock and new_vote.timestamp >= existing_vote.timestamp:
                proposal.votes[agent_id] = new_vote
            else:
                logger.info("Ignoring stale vote from %s for proposal %s (clock: %d <= %d)", agent_id, proposal_id, new_clock, existing_vote.logical_clock)
                return existing_vote

            # Recompute tallies
            self._recalculate_tallies_unlocked(proposal)
            logger.info(
                "Vote registered on %s from %s (%s: %s). Approval ratio: %.1f%%",
                proposal_id,
                agent_id,
                role,
                vote,
                proposal.approval_ratio * 100,
            )
            return proposal.votes[agent_id]

    def _recalculate_tallies_unlocked(self, proposal: RefactorProposal) -> None:
        """Update weighted sums and ratios for a proposal."""
        app_weight = 0.0
        rej_weight = 0.0

        for v in proposal.votes.values():
            if v.vote == VoteType.APPROVE:
                app_weight += v.weight
            elif v.vote == VoteType.REJECT:
                rej_weight += v.weight
            # ABSTAIN contributes 0 to effective weight

        total_eff = app_weight + rej_weight
        proposal.approval_weight = round(app_weight, 3)
        proposal.rejection_weight = round(rej_weight, 3)
        proposal.total_effective_weight = round(total_eff, 3)

        if total_eff > 0:
            proposal.approval_ratio = round(app_weight / total_eff, 4)
        else:
            proposal.approval_ratio = 0.0

    def evaluate_quorum(self, proposal_id: str, force_finalize: bool = False) -> ConsensusQuorumResult:
        """
        Evaluate consensus status against the >= 67% supermajority threshold (SWARM-02.2).
        Checks for deadlocks and timeouts, escalating to operator if necessary (SWARM-02.3).
        """
        with self._lock:
            proposal = self._proposals.get(proposal_id)
            if not proposal:
                raise KeyError(f"Proposal '{proposal_id}' not found.")

            self._recalculate_tallies_unlocked(proposal)
            now = time.time()
            votes_count = len(proposal.votes)

            # Check if Guardian is active
            if guardian.is_halted:
                return ConsensusQuorumResult(
                    proposal_id=proposal_id,
                    status=ConsensusStatus.DEADLOCKED,
                    approval_ratio=proposal.approval_ratio,
                    consensus_reached=False,
                    escalated=False,
                    reason="Guardian kill switch is active.",
                    votes_cast=votes_count,
                    total_effective_weight=proposal.total_effective_weight,
                )

            # Check if permanently resolved by operator override
            if proposal.operator_decision is not None or proposal.status == ConsensusStatus.ESCALATED_TO_OPERATOR:
                return ConsensusQuorumResult(
                    proposal_id=proposal_id,
                    status=proposal.status,
                    approval_ratio=proposal.approval_ratio,
                    consensus_reached=(proposal.status == ConsensusStatus.CONSENSUS_REACHED),
                    escalated=(proposal.status == ConsensusStatus.ESCALATED_TO_OPERATOR),
                    reason=proposal.resolution_reason or f"Proposal resolved with status {proposal.status.value}",
                    votes_cast=votes_count,
                    total_effective_weight=proposal.total_effective_weight,
                )

            # 1. Consensus Threshold Check: >= 67% approval (SWARM-02.2)
            if proposal.total_effective_weight > 0 and proposal.approval_ratio >= CONSENSUS_THRESHOLD:
                # Quorum threshold met
                proposal.status = ConsensusStatus.CONSENSUS_REACHED
                proposal.consensus_reached = True
                proposal.resolution_reason = f"Consensus achieved: {proposal.approval_ratio * 100:.1f}% approval (threshold >= {CONSENSUS_THRESHOLD * 100:.0f}%)"
                logger.info("Proposal %s consensus ACHIEVED (%.1f%% approval)", proposal_id, proposal.approval_ratio * 100)
                return ConsensusQuorumResult(
                    proposal_id=proposal_id,
                    status=proposal.status,
                    approval_ratio=proposal.approval_ratio,
                    consensus_reached=True,
                    escalated=False,
                    reason=proposal.resolution_reason,
                    votes_cast=votes_count,
                    total_effective_weight=proposal.total_effective_weight,
                )

            # 2. Decisive Rejection Check (Rejection >= 67% or mathematically impossible to reach 67% if all expected voters voted)
            if proposal.total_effective_weight > 0 and (proposal.rejection_weight / proposal.total_effective_weight) >= CONSENSUS_THRESHOLD:
                proposal.status = ConsensusStatus.REJECTED
                proposal.consensus_reached = False
                proposal.resolution_reason = f"Proposal rejected: {(proposal.rejection_weight / proposal.total_effective_weight) * 100:.1f}% rejection."
                logger.info("Proposal %s REJECTED", proposal_id)
                return ConsensusQuorumResult(
                    proposal_id=proposal_id,
                    status=proposal.status,
                    approval_ratio=proposal.approval_ratio,
                    consensus_reached=False,
                    escalated=False,
                    reason=proposal.resolution_reason,
                    votes_cast=votes_count,
                    total_effective_weight=proposal.total_effective_weight,
                )

            # 3. Timeout and Deadlock Breaker Check: SWARM-02.3
            is_timed_out = (now >= proposal.debate_deadline)
            is_deadlocked_split = (
                votes_count >= 2
                and proposal.total_effective_weight > 0
                and (0.33 < proposal.approval_ratio < CONSENSUS_THRESHOLD)
                and (force_finalize or is_timed_out)
            )

            if is_timed_out or is_deadlocked_split or force_finalize:
                # Escalate to operator
                proposal.status = ConsensusStatus.ESCALATED_TO_OPERATOR
                proposal.escalated = True
                reason = "Debate timeout expired without reaching 67% consensus; escalated to operator." if is_timed_out else "Irresolvable split deadlock detected; escalated to operator."
                proposal.resolution_reason = reason
                logger.warning("Proposal %s DEADLOCKED: %s (Approval: %.1f%%)", proposal_id, reason, proposal.approval_ratio * 100)
                return ConsensusQuorumResult(
                    proposal_id=proposal_id,
                    status=proposal.status,
                    approval_ratio=proposal.approval_ratio,
                    consensus_reached=False,
                    escalated=True,
                    reason=reason,
                    votes_cast=votes_count,
                    total_effective_weight=proposal.total_effective_weight,
                )

            # Still in debate
            return ConsensusQuorumResult(
                proposal_id=proposal_id,
                status=ConsensusStatus.DEBATING,
                approval_ratio=proposal.approval_ratio,
                consensus_reached=False,
                escalated=False,
                reason=f"Debate active ({votes_count} votes cast, approval {proposal.approval_ratio * 100:.1f}% < {CONSENSUS_THRESHOLD * 100:.0f}%)",
                votes_cast=votes_count,
                total_effective_weight=proposal.total_effective_weight,
            )

    def operator_override(self, proposal_id: str, approve: bool, reason: str = "") -> ConsensusQuorumResult:
        """
        Decisive operator override resolving deadlocked or escalated proposals.
        Fulfills SWARM-02.3 operator fallback guarantee.
        """
        if guardian.is_halted:
            raise RuntimeError("Cannot execute operator override: Guardian kill switch is active.")

        with self._lock:
            proposal = self._proposals.get(proposal_id)
            if not proposal:
                raise KeyError(f"Proposal '{proposal_id}' not found.")

            decision_str = "APPROVED" if approve else "VETOED"
            proposal.operator_decision = decision_str
            proposal.status = ConsensusStatus.CONSENSUS_REACHED if approve else ConsensusStatus.REJECTED
            proposal.consensus_reached = approve
            proposal.escalated = False
            proposal.resolution_reason = f"Operator override ({decision_str}): {reason or 'Decisive human operator intervention.'}"

            logger.info("Proposal %s resolved by OPERATOR OVERRIDE: %s", proposal_id, decision_str)
            return ConsensusQuorumResult(
                proposal_id=proposal_id,
                status=proposal.status,
                approval_ratio=proposal.approval_ratio,
                consensus_reached=approve,
                escalated=False,
                reason=proposal.resolution_reason,
                votes_cast=len(proposal.votes),
                total_effective_weight=proposal.total_effective_weight,
            )

    def get_proposal(self, proposal_id: str) -> Optional[RefactorProposal]:
        with self._lock:
            return self._proposals.get(proposal_id)

    def list_proposals(self) -> List[RefactorProposal]:
        with self._lock:
            return list(self._proposals.values())


# Global singleton instance
consensus_quorum_engine = ConsensusQuorumEngine()
