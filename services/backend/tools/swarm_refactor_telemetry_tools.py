"""
Swarm Refactoring Telemetry & CyberHUD Broadcast Tools (Milestone 53 Phase 5).
Requirements: SWARM-05.1, SWARM-05.2

Registers:
- broadcast_swarm_refactor_telemetry (Tier 0)
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.swarm.consensus_quorum_engine import consensus_quorum_engine
from services.backend.swarm.task_auction_governor import task_auction_governor
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager


class BroadcastSwarmRefactorTelemetryArgs(BaseModel):
    proposal_id: Optional[str] = Field(default=None, description="Optional active proposal ID to include in telemetry")


@registry.register(
    name="broadcast_swarm_refactor_telemetry",
    tier=0,
    description="Gathers live multi-agent topology, VRAM allocations, active worktrees, and consensus tallies for CyberHUD.",
    args_schema=BroadcastSwarmRefactorTelemetryArgs,
    preview_fn=lambda a: "Broadcast Swarm Refactor telemetry to CyberHUD"
)
def broadcast_swarm_refactor_telemetry(
    proposal_id: Optional[str] = None,
) -> Dict[str, Any]:
    vram_status = task_auction_governor.get_vram_status()
    worktree_status = worktree_enclave_manager.get_status()

    # Active proposal details
    active_prop_data = None
    if proposal_id:
        prop = consensus_quorum_engine.get_proposal(proposal_id)
    else:
        all_props = consensus_quorum_engine.list_proposals()
        prop = all_props[-1] if all_props else None

    if prop:
        active_prop_data = {
            "proposalId": prop.proposal_id,
            "title": prop.title,
            "status": prop.status.value,
            "approvalRatio": prop.approval_ratio,
            "consensusThreshold": 0.67,
            "diffSnippet": prop.diff_summary,
            "mutations": [],
        }

    # Agent node topology
    active_agents = []
    tasks = task_auction_governor.list_tasks()
    for t in tasks:
        active_agents.append({
            "agentId": t.assigned_agent_id or "unassigned",
            "role": t.role_required.value,
            "status": t.status.value,
            "modelName": "phenom-jarvis:8b",
            "vramMb": t.estimated_vram_mb,
        })

    payload = {
        "activeAgents": active_agents,
        "worktrees": [
            {
                "enclaveId": enc.enclave_id,
                "branchName": enc.branch_name,
                "worktreePath": enc.worktree_path,
                "isSandboxed": enc.is_sandboxed,
            }
            for enc in worktree_status.enclaves
        ],
        "allocatedVramMb": vram_status.allocated_vram_mb,
        "totalVramBudgetMb": vram_status.total_vram_budget_mb,
        "activeProposal": active_prop_data,
        "isGuardianHalted": guardian.is_halted,
    }

    return {
        "type": "SWARM_REFACTOR_TELEMETRY",
        "payload": payload,
    }
