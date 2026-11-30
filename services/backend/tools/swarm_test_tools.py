"""
Phenom Autonomous Test Synthesizer & Worktree Test Runner Tools (Milestone 53 Phase 4).
Requirements: SWARM-04.1, SWARM-04.2, SWARM-04.3

Registers:
- synthesize_targeted_regression_tests (Tier 1)
- execute_worktree_regression_suite (Tier 1)
- rollback_worktree_enclave (Tier 1)
- inspect_worktree_test_status (Tier 0)
"""

from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.swarm.test_synthesizer import test_synthesizer
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager
from services.backend.swarm.worktree_test_runner import worktree_test_runner


# =========================================================================
# Args Schemas
# =========================================================================

class SynthesizeTargetedTestsArgs(BaseModel):
    enclave_id: str = Field(description="Enclave ID containing the code to test")
    target_file: str = Field(description="File path relative to enclave containing the target functions")
    target_functions: Optional[List[str]] = Field(default=None, description="Specific function names to test")
    output_test_file: Optional[str] = Field(default=None, description="Output test file path relative to enclave")


class ExecuteWorktreeTestsArgs(BaseModel):
    enclave_id: str = Field(description="Enclave ID in which to execute tests")
    test_file_path: Optional[str] = Field(default=None, description="Specific test file or directory to execute")
    timeout_seconds: float = Field(default=60.0, description="Max execution duration before timeout kill")
    auto_rollback_on_failure: bool = Field(default=True, description="Whether to atomically rollback on test failure")


class RollbackWorktreeArgs(BaseModel):
    enclave_id: str = Field(description="Enclave ID to restore to clean base commit")


class InspectWorktreeTestStatusArgs(BaseModel):
    enclave_id: str = Field(description="Enclave ID to inspect")


# =========================================================================
# Tool Registrations
# =========================================================================

@registry.register(
    name="synthesize_targeted_regression_tests",
    tier=1,
    description="Synthesizes targeted pytest unit tests for modified functions aiming for >80% branch coverage.",
    args_schema=SynthesizeTargetedTestsArgs,
    preview_fn=lambda a: f"Synthesize regression tests for '{a.get('target_file')}' in enclave '{a.get('enclave_id')}'"
)
def synthesize_targeted_regression_tests(
    enclave_id: str,
    target_file: str,
    target_functions: Optional[List[str]] = None,
    output_test_file: Optional[str] = None,
) -> Dict[str, Any]:
    enclave = worktree_enclave_manager.get_enclave(enclave_id)
    if not enclave:
        raise KeyError(f"Enclave '{enclave_id}' not found.")

    worktree_path = Path(enclave.worktree_path)
    file_path = (worktree_path / target_file).resolve()
    if not worktree_enclave_manager.is_path_confined(enclave_id, str(file_path)):
        raise PermissionError(f"Target file '{target_file}' escapes enclave sandbox.")

    if not file_path.exists():
        raise FileNotFoundError(f"Target file '{file_path}' does not exist.")

    source_code = file_path.read_text(encoding="utf-8")
    out_rel = output_test_file or f"test_synthetic_{file_path.stem}.py"
    out_abs = (worktree_path / out_rel).resolve()

    res = test_synthesizer.synthesize_tests_for_code(
        code=source_code,
        module_name=file_path.stem,
        target_functions=target_functions,
        output_file_path=str(out_abs),
    )

    return {
        "success": res.total_tests_generated > 0,
        "target_file": target_file,
        "test_file_path": out_rel,
        "total_tests_generated": res.total_tests_generated,
        "estimated_branch_coverage": res.estimated_branch_coverage,
        "elapsed_ms": res.elapsed_ms,
    }


@registry.register(
    name="execute_worktree_regression_suite",
    tier=1,
    description="Executes test suites in worktree enclave sandbox with automatic atomic rollback on failure.",
    args_schema=ExecuteWorktreeTestsArgs,
    preview_fn=lambda a: f"Execute worktree regression suite in enclave '{a.get('enclave_id')}' (auto_rollback={a.get('auto_rollback_on_failure', True)})"
)
def execute_worktree_regression_suite(
    enclave_id: str,
    test_file_path: Optional[str] = None,
    timeout_seconds: float = 60.0,
    auto_rollback_on_failure: bool = True,
) -> Dict[str, Any]:
    res = worktree_test_runner.run_tests_in_worktree(
        enclave_id=enclave_id,
        test_file_path=test_file_path,
        timeout_seconds=timeout_seconds,
        auto_rollback_on_failure=auto_rollback_on_failure,
    )
    return {
        "success": res.success,
        "exit_code": res.exit_code,
        "passed_count": res.passed_count,
        "failed_count": res.failed_count,
        "skipped_count": res.skipped_count,
        "duration_seconds": res.duration_seconds,
        "rollback_triggered": res.rollback_triggered,
        "rollback_success": res.rollback_success,
        "error_summary": res.error_summary,
    }


@registry.register(
    name="rollback_worktree_enclave",
    tier=1,
    description="Atomically rolls back a worktree enclave to its base commit and cleans all untracked artifacts.",
    args_schema=RollbackWorktreeArgs,
    preview_fn=lambda a: f"Atomically rollback worktree enclave '{a.get('enclave_id')}' to base commit"
)
def rollback_worktree_enclave(enclave_id: str) -> Dict[str, Any]:
    ok = worktree_test_runner.rollback_worktree(enclave_id)
    return {
        "success": ok,
        "enclave_id": enclave_id,
        "restored_to_base_commit": ok,
    }


@registry.register(
    name="inspect_worktree_test_status",
    tier=0,
    description="Inspects worktree sandbox status, enclave health, and git status.",
    args_schema=InspectWorktreeTestStatusArgs,
    preview_fn=lambda a: f"Inspect worktree test status for '{a.get('enclave_id')}'"
)
def inspect_worktree_test_status(enclave_id: str) -> Dict[str, Any]:
    enclave = worktree_enclave_manager.get_enclave(enclave_id)
    if not enclave:
        raise KeyError(f"Enclave '{enclave_id}' not found.")

    return {
        "enclave_id": enclave.enclave_id,
        "state": enclave.state.value,
        "branch_name": enclave.branch_name,
        "base_commit": enclave.base_commit,
        "worktree_path": enclave.worktree_path,
        "is_sandboxed": enclave.is_sandboxed,
    }
