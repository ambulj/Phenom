"""
Unit test suite for Sovereign Git Worktree Enclave & Multi-Agent Workspace Partitioning (Milestone 53 Phase 1).
Requirements: SWARM-01.1, SWARM-01.2, SWARM-01.3
"""

import os
from pathlib import Path
import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import (
    AgentRole,
    WorktreeEnclave,
    WorktreePruneResult,
    WorktreeState,
    WorktreeStatus,
)
from services.backend.swarm.worktree_enclave_manager import (
    WorktreeEnclaveManager,
    worktree_enclave_manager,
)
from services.backend.tools.worktree_tools import (
    provision_worktree_enclave,
    inspect_worktree_enclaves,
    prune_worktree_enclave,
)


@pytest.fixture(autouse=True)
def cleanup_worktrees_and_guardian():
    """Ensure clean worktree directory and guardian state before and after each test."""
    guardian.resume()
    yield
    guardian.resume()
    worktree_enclave_manager.prune_all_enclaves()


def test_worktree_schemas_validation():
    """Validates schemas for worktree enclaves, states, status telemetry, and prune results."""
    enclave = WorktreeEnclave(
        enclave_id="enc_test123",
        agent_id="agent_coder1",
        role=AgentRole.CODER,
        worktree_path="C:/Phenom/.phenom_worktrees/enc_test123",
        branch_name="phenom-swarm/agent_coder1_enc_test123",
        base_commit="HEAD",
        creation_latency_ms=184.2,
        state=WorktreeState.ACTIVE,
        is_sandboxed=True,
    )
    assert enclave.enclave_id == "enc_test123"
    assert enclave.role == AgentRole.CODER
    assert enclave.creation_latency_ms < 500.0

    status = WorktreeStatus(
        is_active=True,
        total_active_enclaves=1,
        enclaves=[enclave],
        average_creation_latency_ms=184.2,
        total_disk_usage_mb=12.5,
        orphans_detected=0,
    )
    assert status.total_active_enclaves == 1

    prune = WorktreePruneResult(
        enclave_id="enc_test123",
        worktree_path="C:/Phenom/.phenom_worktrees/enc_test123",
        branch_name="phenom-swarm/agent_coder1_enc_test123",
        branch_deleted=True,
        directory_removed=True,
        git_pruned=True,
        elapsed_ms=45.2,
        reclaimed_bytes=1024000,
        success=True,
    )
    assert prune.success is True
    assert prune.branch_deleted is True


def test_worktree_provisioning_latency_and_isolation():
    """Verifies sub-500ms provisioning and isolated worktree creation (SWARM-01.1)."""
    enclave = worktree_enclave_manager.provision_enclave(
        agent_id="test_coder",
        role=AgentRole.CODER,
        base_commit="HEAD",
    )

    try:
        assert enclave.creation_latency_ms < 500.0, f"Creation latency {enclave.creation_latency_ms}ms exceeded 500ms SLA"
        assert Path(enclave.worktree_path).exists()
        assert ".phenom_worktrees" in enclave.worktree_path
        assert enclave.branch_name.startswith("phenom-swarm/test_coder_")
        assert enclave.state == WorktreeState.ACTIVE

        # Verify enclave is tracked in status
        status = worktree_enclave_manager.get_status()
        assert status.total_active_enclaves >= 1
        assert any(e.enclave_id == enclave.enclave_id for e in status.enclaves)
    finally:
        worktree_enclave_manager.prune_enclave(enclave.enclave_id)


def test_file_system_sandbox_path_confinement():
    """Verifies path containment assertions blocking path escape (SWARM-01.2)."""
    enclave = worktree_enclave_manager.provision_enclave(
        agent_id="test_security",
        role=AgentRole.ARCHITECT,
    )

    try:
        eid = enclave.enclave_id

        # 1. Internal path inside worktree passes
        assert worktree_enclave_manager.is_path_confined(eid, "services/backend/main.py") is True
        assert worktree_enclave_manager.is_path_confined(eid, os.path.join(enclave.worktree_path, "subfolder/file.py")) is True

        # 2. Directory traversal escaping worktree fails
        assert worktree_enclave_manager.is_path_confined(eid, "../outside_file.txt") is False
        assert worktree_enclave_manager.is_path_confined(eid, "../../sensitive.env") is False

        # 3. Arbitrary system root paths fail
        assert worktree_enclave_manager.is_path_confined(eid, "C:/Windows/System32/cmd.exe") is False
    finally:
        worktree_enclave_manager.prune_enclave(enclave.enclave_id)


def test_atomic_zero_trace_recycling_and_pruning():
    """Verifies atomic teardown, branch deletion, and zero lingering artifacts (SWARM-01.3)."""
    enclave = worktree_enclave_manager.provision_enclave(
        agent_id="test_prune",
        role=AgentRole.TESTER,
    )
    worktree_path = Path(enclave.worktree_path)
    assert worktree_path.exists()

    result = worktree_enclave_manager.prune_enclave(enclave.enclave_id, delete_branch=True)

    assert result.success is True
    assert result.directory_removed is True
    assert not worktree_path.exists()

    # Confirm enclave is removed from status
    status = worktree_enclave_manager.get_status()
    assert all(e.enclave_id != enclave.enclave_id for e in status.enclaves)


def test_guardian_kill_switch_blocks_provisioning():
    """Verifies that active Guardian kill switch prevents provisioning and fails closed (Rule 3)."""
    guardian.trigger("Emergency stop during swarm test")

    with pytest.raises(RuntimeError, match="Guardian kill switch is active"):
        worktree_enclave_manager.provision_enclave(agent_id="blocked_agent")


def test_registered_worktree_tools():
    """Verifies tool registration, tier classifications, and safety execution."""
    t_prov = registry.get("provision_worktree_enclave")
    assert t_prov is not None
    assert t_prov.tier == 1

    t_inspect = registry.get("inspect_worktree_enclaves")
    assert t_inspect is not None
    assert t_inspect.tier == 0

    t_prune = registry.get("prune_worktree_enclave")
    assert t_prune is not None
    assert t_prune.tier == 1

    # Execute provision tool
    prov_res = provision_worktree_enclave(role=AgentRole.REVIEWER)
    assert "enclave" in prov_res
    assert prov_res["is_under_500ms_sla"] is True
    eid = prov_res["enclave_id"]

    try:
        # Execute inspect tool
        status_res = inspect_worktree_enclaves()
        assert status_res["total_active_enclaves"] >= 1

        # Execute prune tool
        prune_res = prune_worktree_enclave(enclave_id=eid)
        assert prune_res["success"] is True
    finally:
        worktree_enclave_manager.prune_all_enclaves()
