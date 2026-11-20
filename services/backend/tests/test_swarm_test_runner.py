"""
Unit and Integration Tests for Autonomous Test Synthesizer & Worktree Test Runner.
Milestone 53: Project MULTI-AGENT LOCAL SWARM & CODEBASE REFACTORING CO-PILOT
Phase 53-04: SWARM-04.1, SWARM-04.2, SWARM-04.3
"""

import ast
import subprocess
from pathlib import Path
import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import AgentRole
from services.backend.swarm.test_synthesizer import test_synthesizer
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager
from services.backend.swarm.worktree_test_runner import worktree_test_runner
from services.backend.tools.swarm_test_tools import (
    execute_worktree_regression_suite,
    inspect_worktree_test_status,
    rollback_worktree_enclave,
    synthesize_targeted_regression_tests,
)


@pytest.fixture(autouse=True)
def clean_guardian_and_state():
    guardian.resume()
    yield
    guardian.resume()


# =========================================================================
# 1. SWARM-04.1: Autonomous Test Synthesizer (>80% Branch Coverage)
# =========================================================================

def test_test_synthesizer_generates_targeted_pytest_cases():
    code = """def calculate_discount(price: float, rate: float = 0.1) -> float:
    if price < 0 or rate < 0:
        raise ValueError("Invalid negative values")
    if rate > 1.0:
        return price
    return price * (1.0 - rate)

def format_summary(items: list, title: str) -> str:
    if not items:
        return f"{title}: None"
    return f"{title}: {len(items)} items"
"""
    res = test_synthesizer.synthesize_tests_for_code(
        code=code,
        module_name="discount_service",
    )

    assert res.total_tests_generated == 4  # 2 tests per function
    assert res.estimated_branch_coverage >= 80.0
    assert len(res.test_cases) == 4

    # Assert valid Python syntax
    parsed = ast.parse(res.generated_code)
    assert isinstance(parsed, ast.Module)

    # Check for nominal and boundary test cases
    assert "test_calculate_discount_nominal" in res.generated_code
    assert "test_calculate_discount_edge_boundary" in res.generated_code
    assert "test_format_summary_nominal" in res.generated_code
    assert "test_format_summary_edge_boundary" in res.generated_code


# =========================================================================
# 2. SWARM-04.2: Sandbox Test Execution Inside Ephemeral Worktree
# =========================================================================

def test_worktree_test_runner_sandbox_execution_success():
    enclave = worktree_enclave_manager.provision_enclave(
        role=AgentRole.TESTER,
        no_checkout=True,
    )
    enc_id = enclave.enclave_id
    worktree_path = Path(enclave.worktree_path)

    try:
        # Create module inside worktree
        mod_file = worktree_path / "math_helper.py"
        mod_file.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

        # Create test inside worktree
        test_file = worktree_path / "test_math_helper.py"
        test_code = """from math_helper import add

def test_add_nominal():
    assert add(2, 3) == 5

def test_add_zero():
    assert add(0, 0) == 0
"""
        test_file.write_text(test_code, encoding="utf-8")

        # Execute tests inside worktree
        res = worktree_test_runner.run_tests_in_worktree(
            enclave_id=enc_id,
            test_file_path="test_math_helper.py",
            timeout_seconds=30.0,
            auto_rollback_on_failure=True,
        )

        assert res.success is True
        assert res.exit_code == 0
        assert res.passed_count == 2
        assert res.failed_count == 0
        assert res.rollback_triggered is False

    finally:
        worktree_enclave_manager.prune_enclave(enc_id)


# =========================================================================
# 3. SWARM-04.3: Automated Atomic Rollback on Test Failure
# =========================================================================

def test_worktree_test_runner_auto_rollback_on_failure():
    enclave = worktree_enclave_manager.provision_enclave(
        role=AgentRole.TESTER,
        no_checkout=True,
    )
    enc_id = enclave.enclave_id
    worktree_path = Path(enclave.worktree_path)

    try:
        # Commit a baseline clean file to the ephemeral branch
        baseline_file = worktree_path / "baseline_component.py"
        baseline_file.write_text("STATE = 'CLEAN_BASELINE'\n", encoding="utf-8")
        subprocess.run(["git", "add", "baseline_component.py"], cwd=str(worktree_path), capture_output=True)
        subprocess.run(["git", "commit", "-m", "baseline", "--no-verify"], cwd=str(worktree_path), capture_output=True)

        # Mutate the file with buggy code and add a failing test
        baseline_file.write_text("STATE = 'BROKEN_MUTATION'\n", encoding="utf-8")
        failing_test = worktree_path / "test_failing.py"
        failing_test.write_text("from baseline_component import STATE\n\ndef test_regression():\n    assert STATE == 'CLEAN_BASELINE'\n", encoding="utf-8")

        # Execute tests - should fail and trigger atomic auto-rollback
        res = worktree_test_runner.run_tests_in_worktree(
            enclave_id=enc_id,
            test_file_path="test_failing.py",
            timeout_seconds=30.0,
            auto_rollback_on_failure=True,
        )

        assert res.success is False
        assert res.rollback_triggered is True
        assert res.rollback_success is True

        # Assert working directory inside worktree was restored to clean baseline!
        restored_content = baseline_file.read_text(encoding="utf-8")
        assert restored_content == "STATE = 'CLEAN_BASELINE'\n"
        assert not failing_test.exists()  # Untracked test file was purged by clean -fd

    finally:
        worktree_enclave_manager.prune_enclave(enc_id)


# =========================================================================
# 4. Guardian Kill Switch SLA (<25ms)
# =========================================================================

def test_guardian_kill_switch_blocks_test_execution():
    guardian.trigger("emergency_halt_test")
    assert guardian.is_halted

    with pytest.raises(RuntimeError, match="Guardian kill switch is active"):
        worktree_test_runner.run_tests_in_worktree(
            enclave_id="enc_dummy",
            test_file_path="test_dummy.py",
        )

    guardian.resume()
    assert not guardian.is_halted


# =========================================================================
# 5. Safety-Wrapped Tools Registration & Execution
# =========================================================================

def test_registered_swarm_test_tools():
    # 1. Assert registry and tiers
    t_synth = registry.get("synthesize_targeted_regression_tests")
    assert t_synth is not None
    assert t_synth.tier == 1

    t_exec = registry.get("execute_worktree_regression_suite")
    assert t_exec is not None
    assert t_exec.tier == 1

    t_rollback = registry.get("rollback_worktree_enclave")
    assert t_rollback is not None
    assert t_rollback.tier == 1

    t_inspect = registry.get("inspect_worktree_test_status")
    assert t_inspect is not None
    assert t_inspect.tier == 0

    # 2. Test tool execution within an ephemeral enclave
    enclave = worktree_enclave_manager.provision_enclave(role=AgentRole.CODER, no_checkout=True)
    enc_id = enclave.enclave_id
    worktree_path = Path(enclave.worktree_path)

    try:
        # Create a file
        f = worktree_path / "greeting.py"
        f.write_text("def hello(name: str) -> str:\n    return f'Hello, {name}'\n", encoding="utf-8")

        # Synthesize tests via tool
        synth_res = synthesize_targeted_regression_tests(
            enclave_id=enc_id,
            target_file="greeting.py",
        )
        assert synth_res["success"] is True
        assert synth_res["total_tests_generated"] >= 2
        assert synth_res["estimated_branch_coverage"] >= 80.0

        # Execute tests via tool
        exec_res = execute_worktree_regression_suite(
            enclave_id=enc_id,
            test_file_path=synth_res["test_file_path"],
        )
        assert exec_res["success"] is True
        assert exec_res["passed_count"] >= 2
        assert exec_res["failed_count"] == 0

        # Inspect status via tool
        status_res = inspect_worktree_test_status(enclave_id=enc_id)
        assert status_res["enclave_id"] == enc_id
        assert status_res["is_sandboxed"] is True

        # Rollback via tool
        rb_res = rollback_worktree_enclave(enclave_id=enc_id)
        assert rb_res["success"] is True

    finally:
        worktree_enclave_manager.prune_enclave(enc_id)
