"""
Full End-to-End Integration & 100-Cycle Guardian SLA Benchmark for Milestone 53.
Milestone 53: Project MULTI-AGENT LOCAL SWARM & CODEBASE REFACTORING CO-PILOT
Phase 53-05: SWARM-05.1, SWARM-05.2, SWARM-05.3
"""

import ast
import time
from pathlib import Path
import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import (
    ASTTransformType,
    AgentRole,
    ConsensusStatus,
    TaskPriority,
    TaskStatus,
    VoteType,
)
from services.backend.swarm.ast_safety_verifier import ast_safety_verifier
from services.backend.swarm.ast_transformer import ast_transformer
from services.backend.swarm.consensus_quorum_engine import consensus_quorum_engine
from services.backend.swarm.task_auction_governor import task_auction_governor
from services.backend.swarm.test_synthesizer import test_synthesizer
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager
from services.backend.swarm.worktree_test_runner import worktree_test_runner
from services.backend.tools.ast_refactor_tools import transform_code_ast
from services.backend.tools.swarm_refactor_consensus_tools import (
    operator_resolve_quorum,
    resolve_consensus_quorum,
    submit_and_auction_refactor_task,
    submit_refactor_proposal_and_vote,
)
from services.backend.tools.swarm_refactor_telemetry_tools import (
    broadcast_swarm_refactor_telemetry,
)
from services.backend.tools.swarm_test_tools import (
    execute_worktree_regression_suite,
    synthesize_targeted_regression_tests,
)
from services.backend.tools.worktree_tools import (
    prune_worktree_enclave,
    provision_worktree_enclave,
)


@pytest.fixture(autouse=True)
def clean_guardian_and_state():
    guardian.resume()
    task_auction_governor.emergency_halt()
    consensus_quorum_engine.emergency_halt()
    yield
    guardian.resume()


# =========================================================================
# 1. Full Multi-Agent Swarm Refactoring Lifecycle (E2E Integration)
# =========================================================================

def test_end_to_end_swarm_refactoring_lifecycle():
    # Step 1: Provision isolated worktree enclave (SWARM-01.1)
    prov_res = provision_worktree_enclave(role=AgentRole.CODER, no_checkout=True)
    assert prov_res["enclave_id"] is not None
    assert prov_res["is_under_500ms_sla"] is True
    enc_id = prov_res["enclave_id"]
    worktree_path = Path(prov_res["worktree_path"])

    try:
        # Step 2: Submit & auction refactor task strictly within 5.5GB VRAM (SWARM-02.1)
        auction_res = submit_and_auction_refactor_task(
            title="Refactor Storage Controller",
            description="Eliminate dead imports and add strict typing",
            role_required=AgentRole.CODER,
            priority=TaskPriority.HIGH,
            estimated_vram_mb=2048,
            enclave_id=enc_id,
        )
        assert auction_res["success"] is True
        assert auction_res["status"] == "ASSIGNED"
        task_id = auction_res["task_id"]

        # Step 3: Write component to worktree and perform AST transformation (SWARM-03.1)
        comp_file = worktree_path / "storage_controller.py"
        source_code = """import os
import sys
import unused_math

def retrieve_item(key, fallback="default"):
    return os.environ.get(key, fallback)
"""
        comp_file.write_text(source_code, encoding="utf-8")

        trans_res = transform_code_ast(
            file_path=str(comp_file),
            transforms=[ASTTransformType.PRUNE_UNUSED_IMPORTS, ASTTransformType.INJECT_TYPE_ANNOTATIONS],
            type_annotations={"retrieve_item": {"args": {"key": "str", "fallback": "str"}, "return": "str"}},
            enclave_id=enc_id,
            write_to_disk=True,
        )
        assert trans_res["success"] is True
        assert trans_res["syntax_valid"] is True
        assert trans_res["written_to_disk"] is True

        # Step 4: Verify AST safety invariants (SWARM-03.2)
        transformed_code = comp_file.read_text(encoding="utf-8")
        assert "unused_math" not in transformed_code
        assert "sys" not in transformed_code
        assert "key: str" in transformed_code
        assert "-> str:" in transformed_code

        # Step 5: Synthesize targeted regression tests (SWARM-04.1)
        synth_res = synthesize_targeted_regression_tests(
            enclave_id=enc_id,
            target_file="storage_controller.py",
        )
        assert synth_res["success"] is True
        assert synth_res["total_tests_generated"] >= 2
        assert synth_res["estimated_branch_coverage"] >= 80.0

        # Step 6: Sandbox test execution inside worktree (SWARM-04.2)
        exec_res = execute_worktree_regression_suite(
            enclave_id=enc_id,
            test_file_path=synth_res["test_file_path"],
        )
        assert exec_res["success"] is True
        assert exec_res["passed_count"] >= 2
        assert exec_res["failed_count"] == 0

        # Step 7: Multi-agent consensus debate and weighted quorum (SWARM-02.2)
        prop_res = submit_refactor_proposal_and_vote(
            task_id=task_id,
            enclave_id=enc_id,
            proposer_agent_id="agent_coder_01",
            title="Storage Controller Typing & Import Pruning",
            diff_summary=trans_res["diff_unified"],
            vote_agent_id="agent_reviewer_01",
            vote_role=AgentRole.REVIEWER,
            vote=VoteType.APPROVE,
            rationale="All types strictly checked and tests pass",
        )
        assert prop_res["success"] is True
        prop_id = prop_res["proposal_id"]

        # Additional Tester vote to reach supermajority
        submit_refactor_proposal_and_vote(
            proposal_id=prop_id,
            vote_agent_id="agent_tester_01",
            vote_role=AgentRole.TESTER,
            vote=VoteType.APPROVE,
            rationale="100% regression suite passed in sandbox",
        )

        quorum_eval = resolve_consensus_quorum(proposal_id=prop_id)
        assert quorum_eval["result"]["consensus_reached"] is True

        # Step 8: Interactive 1-click operator merge takeover (SWARM-05.2)
        override_res = operator_resolve_quorum(
            proposal_id=prop_id,
            approve=True,
            reason="Human operator 1-click CyberHUD merge",
        )
        assert override_res["result"]["consensus_reached"] is True

    finally:
        # Step 9: Zero-trace enclave pruning & branch recycling (SWARM-01.3)
        prune_res = prune_worktree_enclave(enclave_id=enc_id)
        assert prune_res["success"] is True


# =========================================================================
# 2. SWARM-05.3: 100-Cycle Guardian Kill Switch Emergency Halt SLA (<25ms)
# =========================================================================

def test_100_cycle_guardian_kill_switch_emergency_halt_sla_benchmark():
    latencies_ms = []

    for cycle in range(100):
        # Create active auction and consensus proposals under load
        task = task_auction_governor.submit_task(
            title=f"Mission Task {cycle}",
            description="Active subagent mission",
            estimated_vram_mb=1024,
        )
        task_auction_governor.auction_task(task.task_id)

        prop = consensus_quorum_engine.create_proposal(
            task_id=task.task_id,
            enclave_id=f"enc_{cycle}",
            proposer_agent_id="agent_active",
            title=f"Proposal {cycle}",
            diff_summary="Diff",
        )

        assert task_auction_governor.allocated_vram_mb > 0
        assert prop.status == ConsensusStatus.DEBATING

        # Trigger emergency halt and benchmark SLA
        t_start = time.perf_counter()
        task_auction_governor.emergency_halt()
        consensus_quorum_engine.emergency_halt()
        t_elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        latencies_ms.append(t_elapsed_ms)

        # Assert post-halt safety invariants
        assert task_auction_governor.allocated_vram_mb == 0
        assert prop.status == ConsensusStatus.DEADLOCKED

    max_lat = max(latencies_ms)
    mean_lat = sum(latencies_ms) / len(latencies_ms)
    p99_lat = sorted(latencies_ms)[int(len(latencies_ms) * 0.99)]

    print(f"\n100-Cycle Guardian SLA: Mean={mean_lat:.4f}ms, P99={p99_lat:.4f}ms, Max={max_lat:.4f}ms")

    # Hard SLA: Rule 3 (< 25.0ms)
    assert max_lat < 25.0, f"Guardian emergency stop SLA exceeded: max={max_lat:.3f}ms >= 25.0ms"
    assert mean_lat < 5.0, f"Guardian emergency stop mean latency too high: mean={mean_lat:.3f}ms"


# =========================================================================
# 3. SWARM-05.1: CyberHUD Swarm Refactor Telemetry Broadcast
# =========================================================================

def test_swarm_refactor_telemetry_broadcast():
    assert registry.get("broadcast_swarm_refactor_telemetry") is not None
    assert registry.get("broadcast_swarm_refactor_telemetry").tier == 0

    t_res = broadcast_swarm_refactor_telemetry()
    assert t_res["type"] == "SWARM_REFACTOR_TELEMETRY"
    payload = t_res["payload"]

    assert "activeAgents" in payload
    assert "worktrees" in payload
    assert "allocatedVramMb" in payload
    assert "totalVramBudgetMb" in payload
    assert "isGuardianHalted" in payload
    assert payload["totalVramBudgetMb"] == 5632
