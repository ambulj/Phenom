"""
Phenom AST-Level Code Transformation & Safety Audit Tools (Milestone 53 Phase 3).
Requirements: SWARM-03.1, SWARM-03.2, SWARM-03.3

Registers:
- transform_code_ast (Tier 1)
- inspect_ast_diff_and_safety (Tier 0)
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.schemas.swarm_refactor import (
    ASTTransformType,
)
from services.backend.swarm.ast_safety_verifier import ast_safety_verifier
from services.backend.swarm.ast_transformer import ast_transformer
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager


# =========================================================================
# Args Schemas
# =========================================================================

class TransformCodeASTArgs(BaseModel):
    file_path: Optional[str] = Field(default=None, description="Path to file to transform")
    code: Optional[str] = Field(default=None, description="Raw source code to transform (if file_path omitted)")
    transforms: Optional[List[ASTTransformType]] = Field(
        default=[ASTTransformType.PRUNE_UNUSED_IMPORTS, ASTTransformType.INJECT_TYPE_ANNOTATIONS],
        description="List of AST transformations to execute"
    )
    type_annotations: Optional[Dict[str, Dict[str, Any]]] = Field(
        default=None,
        description="Type annotations map: {func_name: {'args': {'arg1': 'int'}, 'return': 'str'}}"
    )
    signature_migrations: Optional[Dict[str, Dict[str, Any]]] = Field(
        default=None,
        description="Signature migration spec: {func_name: {'rename_to': 'new_func', 'rename_args': {'old': 'new'}}}"
    )
    enclave_id: Optional[str] = Field(default=None, description="Worktree enclave ID to confine file mutation within")
    write_to_disk: bool = Field(default=False, description="Whether to persist transformed code to disk if safe")


class InspectASTDiffAndSafetyArgs(BaseModel):
    code: str = Field(description="Python source code to analyze")
    transforms: Optional[List[ASTTransformType]] = Field(
        default=[ASTTransformType.PRUNE_UNUSED_IMPORTS, ASTTransformType.INJECT_TYPE_ANNOTATIONS],
        description="List of AST transformations to simulate"
    )
    type_annotations: Optional[Dict[str, Dict[str, Any]]] = Field(
        default=None,
        description="Optional type annotations to simulate"
    )


# =========================================================================
# Tool Registrations
# =========================================================================

@registry.register(
    name="transform_code_ast",
    tier=1,
    description="Performs semantic AST code transformations (dead imports, typing injection) and enforces safety invariants.",
    args_schema=TransformCodeASTArgs,
    preview_fn=lambda a: f"Transform code AST for '{a.get('file_path') or 'in-memory buffer'}' (write={a.get('write_to_disk', False)})"
)
def transform_code_ast(
    file_path: Optional[str] = None,
    code: Optional[str] = None,
    transforms: Optional[List[ASTTransformType]] = None,
    type_annotations: Optional[Dict[str, Dict[str, Any]]] = None,
    signature_migrations: Optional[Dict[str, Dict[str, Any]]] = None,
    enclave_id: Optional[str] = None,
    write_to_disk: bool = False,
) -> Dict[str, Any]:
    resolved_path: Optional[Path] = None
    source_code = code

    # If file_path provided, resolve and verify confinement
    if file_path:
        p = Path(file_path)
        if enclave_id:
            if not worktree_enclave_manager.is_path_confined(enclave_id, str(p)):
                raise PermissionError(f"Access denied: path '{file_path}' escapes worktree enclave '{enclave_id}'.")
        resolved_path = p.resolve()
        if not source_code and resolved_path.exists():
            source_code = resolved_path.read_text(encoding="utf-8")

    if not source_code:
        raise ValueError("No source code or valid file provided for AST transformation.")

    result = ast_transformer.transform(
        code=source_code,
        transforms=transforms,
        type_annotations=type_annotations,
        signature_migrations=signature_migrations,
        file_path=str(resolved_path) if resolved_path else None,
    )

    written = False
    if write_to_disk and result.success and resolved_path:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        resolved_path.write_text(result.transformed_code, encoding="utf-8")
        written = True

    return {
        "success": result.success,
        "is_safe": result.safety_report.is_safe,
        "syntax_valid": result.safety_report.syntax_valid,
        "mutations_count": result.mutations_count,
        "mutations": [m.model_dump() for m in result.mutations],
        "diff_unified": result.diff_unified,
        "written_to_disk": written,
        "elapsed_ms": result.elapsed_ms,
        "error_message": result.error_message,
        "transformed_code": result.transformed_code,
    }


@registry.register(
    name="inspect_ast_diff_and_safety",
    tier=0,
    description="Inspects AST modifications, unified diffs, and validates safety invariants without disk writes.",
    args_schema=InspectASTDiffAndSafetyArgs,
    preview_fn=lambda a: "Inspect AST code transformation diff and safety invariants"
)
def inspect_ast_diff_and_safety(
    code: str,
    transforms: Optional[List[ASTTransformType]] = None,
    type_annotations: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    result = ast_transformer.transform(
        code=code,
        transforms=transforms,
        type_annotations=type_annotations,
    )

    return {
        "is_safe": result.safety_report.is_safe,
        "syntax_valid": result.safety_report.syntax_valid,
        "undefined_names": result.safety_report.undefined_names,
        "violations": result.safety_report.violations,
        "mutations_count": result.mutations_count,
        "mutations": [m.model_dump() for m in result.mutations],
        "diff_unified": result.diff_unified,
        "elapsed_ms": result.elapsed_ms,
    }
