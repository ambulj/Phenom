"""
Unit and Integration Tests for AST-Level Refactoring & Semantic Code Transformer.
Milestone 53: Project MULTI-AGENT LOCAL SWARM & CODEBASE REFACTORING CO-PILOT
Phase 53-03: SWARM-03.1, SWARM-03.2, SWARM-03.3
"""

import ast
from pathlib import Path
import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import (
    ASTTransformType,
    AgentRole,
)
from services.backend.swarm.ast_safety_verifier import ast_safety_verifier
from services.backend.swarm.ast_transformer import ast_transformer
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager
from services.backend.tools.ast_refactor_tools import (
    inspect_ast_diff_and_safety,
    transform_code_ast,
)


@pytest.fixture(autouse=True)
def clean_guardian_and_state():
    guardian.resume()
    yield
    guardian.resume()


# =========================================================================
# 1. SWARM-03.1: Dead Import Pruning & Symbol Preservation
# =========================================================================

def test_dead_import_pruning_and_preservation():
    code = """from __future__ import annotations
import math
import os
from collections import defaultdict, deque
import sys

__all__ = ["exported_symbol"]

def process_paths(p):
    d = defaultdict(list)
    return os.path.join(p, "out")
"""
    result = ast_transformer.transform(
        code=code,
        transforms=[ASTTransformType.PRUNE_UNUSED_IMPORTS],
    )

    assert result.success is True
    assert result.safety_report.syntax_valid is True
    assert result.mutations_count > 0

    trans_code = result.transformed_code

    # __future__ must be preserved
    assert "from __future__ import annotations" in trans_code
    # __all__ must be preserved
    assert "__all__" in trans_code
    # os and defaultdict must be preserved
    assert "import os" in trans_code
    assert "from collections import defaultdict" in trans_code

    # math, deque, and sys must be pruned
    assert "math" not in trans_code
    assert "deque" not in trans_code
    assert "sys" not in trans_code

    # Unified diff generated
    assert "-import math" in result.diff_unified or "- import math" in result.diff_unified


# =========================================================================
# 2. SWARM-03.1 & SWARM-03.3: Type Annotation Injection & Typing Imports
# =========================================================================

def test_type_annotation_injection_and_typing_imports():
    code = """def calculate_metrics(values, factor=1.5):
    return {"total": sum(values) * factor}
"""
    type_spec = {
        "calculate_metrics": {
            "args": {
                "values": "List[int]",
                "factor": "float",
            },
            "return": "Dict[str, float]",
        }
    }

    result = ast_transformer.transform(
        code=code,
        transforms=[ASTTransformType.INJECT_TYPE_ANNOTATIONS],
        type_annotations=type_spec,
    )

    assert result.success is True
    assert result.safety_report.syntax_valid is True

    trans_code = result.transformed_code

    # Assert typing imports injected
    assert "from typing import Dict, List" in trans_code

    # Assert parameter annotations
    assert "values: List[int]" in trans_code
    assert "factor: float" in trans_code

    # Assert return annotation
    assert "-> Dict[str, float]:" in trans_code

    # Assert 100% syntax validity by parsing with native ast
    parsed = ast.parse(trans_code)
    assert isinstance(parsed, ast.Module)


# =========================================================================
# 3. SWARM-03.2: AST Safety Verifier (Syntax, Undefined Names, Cycles)
# =========================================================================

def test_ast_safety_verifier_blocks_invalid_syntax_and_undefined_symbols():
    # 1. Invalid Syntax Rejection
    bad_syntax = "def broken_func(:\n    return None"
    is_valid, err, line, col = ast_safety_verifier.validate_syntax(bad_syntax)
    assert is_valid is False
    assert "SyntaxError" in err
    assert line == 1

    # 2. Undefined Names Detection
    code_with_undefined = """def test_func():
    return phantom_variable + unimported_module.call()
"""
    undefined = ast_safety_verifier.find_undefined_names(code_with_undefined)
    assert "phantom_variable" in undefined
    assert "unimported_module" in undefined

    # 3. Circular Dependency Detection
    dep_graph_with_cycle = {
        "module_a": ["module_b"],
        "module_b": ["module_c"],
        "module_c": ["module_a"],
        "module_d": [],
    }
    has_cycle, cycles = ast_safety_verifier.detect_circular_dependencies(dep_graph_with_cycle)
    assert has_cycle is True
    assert len(cycles) > 0
    cycle_nodes = set(cycles[0])
    assert {"module_a", "module_b", "module_c"}.issubset(cycle_nodes)

    # 4. Dependency Graph without Cycle
    dep_graph_clean = {
        "module_a": ["module_b"],
        "module_b": ["module_c"],
        "module_c": [],
    }
    has_cycle_clean, _ = ast_safety_verifier.detect_circular_dependencies(dep_graph_clean)
    assert has_cycle_clean is False


# =========================================================================
# 4. SWARM-03.1: Method Signature Migration
# =========================================================================

def test_method_signature_migration():
    code = """def old_compute(x, y):
    return x + y
"""
    migrations = {
        "old_compute": {
            "rename_to": "new_compute",
            "rename_args": {"y": "count"},
        }
    }

    result = ast_transformer.transform(
        code=code,
        transforms=[ASTTransformType.MIGRATE_METHOD_SIGNATURE],
        signature_migrations=migrations,
    )

    assert result.success is True
    trans_code = result.transformed_code

    assert "def new_compute(x, count):" in trans_code
    assert any(m.mutation_type == "MIGRATED_FUNCTION_NAME" for m in result.mutations)
    assert any(m.mutation_type == "MIGRATED_ARG_NAME" for m in result.mutations)


# =========================================================================
# 5. Worktree Enclave Confinement & Disk Mutation (SWARM-01 + SWARM-03)
# =========================================================================

def test_worktree_enclave_confinement_and_disk_mutation():
    enclave = worktree_enclave_manager.provision_enclave(
        role=AgentRole.CODER,
        no_checkout=True,
    )
    enc_id = enclave.enclave_id
    worktree_path = Path(enclave.worktree_path)

    try:
        # Create a sample python file within the worktree
        target_file = worktree_path / "sample_service.py"
        initial_code = """import os
import unused_lib

def get_data(key):
    return os.environ.get(key)
"""
        target_file.write_text(initial_code, encoding="utf-8")

        # 1. Transform within worktree and write to disk
        res = transform_code_ast(
            file_path=str(target_file),
            transforms=[ASTTransformType.PRUNE_UNUSED_IMPORTS, ASTTransformType.INJECT_TYPE_ANNOTATIONS],
            type_annotations={"get_data": {"args": {"key": "str"}, "return": "Optional[str]"}},
            enclave_id=enc_id,
            write_to_disk=True,
        )

        assert res["success"] is True
        assert res["written_to_disk"] is True

        # Check disk contents
        saved_code = target_file.read_text(encoding="utf-8")
        assert "unused_lib" not in saved_code
        assert "key: str" in saved_code
        assert "Optional[str]" in saved_code
        assert "from typing import Optional" in saved_code

        # 2. Path Escape Guard: attempting mutation outside enclave must fail
        outside_path = str(worktree_path.parent / "escape.py")
        with pytest.raises(PermissionError, match="escapes worktree enclave"):
            transform_code_ast(
                file_path=outside_path,
                code="print('malicious')",
                enclave_id=enc_id,
                write_to_disk=True,
            )

    finally:
        worktree_enclave_manager.prune_enclave(enc_id)


# =========================================================================
# 6. Safety-Wrapped Tools Registration & Execution
# =========================================================================

def test_registered_ast_refactor_tools():
    # 1. Assert Tool Registry Tiers
    t_transform = registry.get("transform_code_ast")
    assert t_transform is not None
    assert t_transform.tier == 1

    t_inspect = registry.get("inspect_ast_diff_and_safety")
    assert t_inspect is not None
    assert t_inspect.tier == 0

    # 2. Test Tool Execution: inspect_ast_diff_and_safety (Tier 0)
    audit = inspect_ast_diff_and_safety(
        code="import math\n\ndef run():\n    return 42\n",
        transforms=[ASTTransformType.PRUNE_UNUSED_IMPORTS],
    )
    assert audit["is_safe"] is True
    assert audit["syntax_valid"] is True
    assert audit["mutations_count"] == 1
    assert "math" in audit["mutations"][0]["target_node"]

    # 3. Test Tool Execution: transform_code_ast (Tier 1) in-memory
    transform_res = transform_code_ast(
        code="def greet(name):\n    return f'Hello {name}'\n",
        transforms=[ASTTransformType.INJECT_TYPE_ANNOTATIONS],
        type_annotations={"greet": {"args": {"name": "str"}, "return": "str"}},
        write_to_disk=False,
    )
    assert transform_res["success"] is True
    assert transform_res["syntax_valid"] is True
    assert "name: str" in transform_res["transformed_code"]
    assert "-> str:" in transform_res["transformed_code"]
