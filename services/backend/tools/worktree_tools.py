"""
Phenom Sovereign Git Worktree Enclave Tools (Milestone 53 Phase 1).
Requirements: SWARM-01.1, SWARM-01.2, SWARM-01.3

Registers:
- provision_worktree_enclave (Tier 1)
- inspect_worktree_enclaves (Tier 0)
- prune_worktree_enclave (Tier 1)
"""

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import AgentRole
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager


class ProvisionWorktreeEnclaveArgs(BaseModel):
    agent_id: Optional[str] = Field(default=None, description="Identifier of the subagent requesting the worktree")
    role: AgentRole = Field(default=AgentRole.CODER, description="Specialized swarm role: ARCHITECT, CODER, REVIEWER, TESTER")
    base_commit: str = Field(default="HEAD", description="Git ref/commit to branch off")
    no_checkout: bool = Field(default=True, description="Whether to use --no-checkout for sub-500ms provisioning")
    sparse_paths: Optional[list[str]] = Field(default=None, description="Specific directories or files to checkout")


class InspectWorktreeEnclavesArgs(BaseModel):
    pass


class PruneWorktreeEnclaveArgs(BaseModel):
    enclave_id: str = Field(description="Unique enclave identifier to recycle and prune")
    delete_branch: bool = Field(default=True, description="Whether to also force-delete the ephemeral git branch")


@registry.register(
    name="provision_worktree_enclave",
    tier=1,
    description="Provisions an isolated git worktree under .phenom_worktrees/ for an autonomous subagent branch (<500ms).",
    args_schema=ProvisionWorktreeEnclaveArgs,
    preview_fn=lambda a: f"Provision isolated git worktree enclave for {a.get('role', 'CODER')} agent '{a.get('agent_id', 'auto')}'"
)
def provision_worktree_enclave(
    agent_id: Optional[str] = None,
    role: AgentRole = AgentRole.CODER,
    base_commit: str = "HEAD",
    no_checkout: bool = True,
    sparse_paths: Optional[list[str]] = None,
) -> Dict[str, Any]:
    enclave = worktree_enclave_manager.provision_enclave(
        agent_id=agent_id,
        role=role,
        base_commit=base_commit,
        no_checkout=no_checkout,
        sparse_paths=sparse_paths,
    )
    return {
        "enclave": enclave.model_dump(),
        "enclave_id": enclave.enclave_id,
        "worktree_path": enclave.worktree_path,
        "branch_name": enclave.branch_name,
        "creation_latency_ms": enclave.creation_latency_ms,
        "is_under_500ms_sla": enclave.creation_latency_ms < 500.0,
    }


@registry.register(
    name="inspect_worktree_enclaves",
    tier=0,
    description="Inspects active git worktree enclaves, disk storage consumption, and sandbox confinement telemetry.",
    args_schema=InspectWorktreeEnclavesArgs,
    preview_fn=lambda a: "Inspect active git worktree enclaves and disk metrics"
)
def inspect_worktree_enclaves() -> Dict[str, Any]:
    return worktree_enclave_manager.get_status().model_dump()


@registry.register(
    name="prune_worktree_enclave",
    tier=1,
    description="Atomically tears down an ephemeral git worktree, prunes git references, and deletes the branch.",
    args_schema=PruneWorktreeEnclaveArgs,
    preview_fn=lambda a: f"Prune worktree enclave '{a.get('enclave_id')}' and delete associated branch"
)
def prune_worktree_enclave(
    enclave_id: str,
    delete_branch: bool = True,
) -> Dict[str, Any]:
    result = worktree_enclave_manager.prune_enclave(
        enclave_id=enclave_id,
        delete_branch=delete_branch,
    )
    return {
        "result": result.model_dump(),
        "success": result.success,
        "reclaimed_bytes": result.reclaimed_bytes,
        "elapsed_ms": result.elapsed_ms,
    }
