"""
Semantic AST Code Transformer for Phenom Swarm.
Milestone 53: Project MULTI-AGENT LOCAL SWARM & CODEBASE REFACTORING CO-PILOT
Requirements: SWARM-03.1, SWARM-03.2, SWARM-03.3

Guarantees:
- Dead import pruning with preservation of __future__, __all__, and active symbol references.
- Type annotation injection for parameters and return types with automatic typing import resolution.
- Method signature migration and symbol updates.
- Granular token-level and node-level AST mutation logs and unified text diffs.
- Automatic integration with ASTSafetyVerifier ensuring 100% valid syntax output.
"""

from __future__ import annotations

import ast
import difflib
import logging
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from services.backend.schemas.swarm_refactor import (
    ASTMutationEntry,
    ASTTransformResult,
    ASTTransformType,
)
from services.backend.swarm.ast_safety_verifier import ast_safety_verifier

logger = logging.getLogger("phenom.swarm.ast_transformer")

COMMON_TYPING_NAMES = {
    "Any", "Callable", "Dict", "Iterable", "Iterator",
    "List", "Optional", "Sequence", "Set", "Tuple", "Union"
}


class ASTTransformer:
    """
    Transforms Python source code using native AST manipulation.
    """

    def transform(
        self,
        code: str,
        transforms: Optional[List[ASTTransformType]] = None,
        type_annotations: Optional[Dict[str, Dict[str, Any]]] = None,
        signature_migrations: Optional[Dict[str, Dict[str, Any]]] = None,
        file_path: Optional[str] = None,
    ) -> ASTTransformResult:
        """
        Executes requested AST transformations on source code.
        """
        start_time = time.perf_counter()
        active_transforms = transforms or [
            ASTTransformType.PRUNE_UNUSED_IMPORTS,
            ASTTransformType.INJECT_TYPE_ANNOTATIONS,
        ]

        mutations: List[ASTMutationEntry] = []

        try:
            tree = ast.parse(code)
        except Exception as e:
            return ASTTransformResult(
                success=False,
                file_path=file_path,
                original_code=code,
                transformed_code=code,
                diff_unified="",
                mutations=[],
                mutations_count=0,
                elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                error_message=f"Initial code parse failed: {str(e)}",
            )

        # 1. Method Signature Migrations
        if ASTTransformType.MIGRATE_METHOD_SIGNATURE in active_transforms and signature_migrations:
            tree, sig_mutations = self._migrate_signatures(tree, signature_migrations)
            mutations.extend(sig_mutations)

        # 2. Type Annotation Injections
        if ASTTransformType.INJECT_TYPE_ANNOTATIONS in active_transforms and type_annotations:
            tree, type_mutations = self._inject_annotations(tree, type_annotations)
            mutations.extend(type_mutations)

        # 3. Dead Import Pruning
        if ASTTransformType.PRUNE_UNUSED_IMPORTS in active_transforms:
            tree, prune_mutations = self._prune_unused_imports(tree)
            mutations.extend(prune_mutations)

        # Generate transformed code string
        try:
            transformed_code = ast.unparse(tree)
        except Exception as e:
            return ASTTransformResult(
                success=False,
                file_path=file_path,
                original_code=code,
                transformed_code=code,
                diff_unified="",
                mutations=mutations,
                mutations_count=len(mutations),
                elapsed_ms=(time.perf_counter() - start_time) * 1000.0,
                error_message=f"AST unparse failed: {str(e)}",
            )

        # Generate unified text diff (SWARM-03.3)
        orig_lines = code.splitlines(keepends=True)
        trans_lines = transformed_code.splitlines(keepends=True)
        diff_unified = "".join(
            difflib.unified_diff(
                orig_lines,
                trans_lines,
                fromfile=f"a/{file_path or 'module.py'}",
                tofile=f"b/{file_path or 'module.py'}",
                n=3,
            )
        )

        # Safety Verification (SWARM-03.2)
        safety_report = ast_safety_verifier.verify_transformation(
            original_code=code,
            transformed_code=transformed_code,
            file_path=file_path,
        )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        return ASTTransformResult(
            success=safety_report.is_safe,
            file_path=file_path,
            original_code=code,
            transformed_code=transformed_code if safety_report.is_safe else code,
            diff_unified=diff_unified,
            mutations=mutations,
            mutations_count=len(mutations),
            safety_report=safety_report,
            elapsed_ms=elapsed_ms,
            error_message=safety_report.diagnostics if not safety_report.is_safe else None,
        )

    def _prune_unused_imports(self, tree: ast.AST) -> Tuple[ast.AST, List[ASTMutationEntry]]:
        """
        Removes unused import aliases and statements from AST while
        protecting __future__, __all__, and used symbol references.
        """
        mutations: List[ASTMutationEntry] = []

        # Find all names explicitly exported via __all__
        all_exports: Set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "__all__":
                        if isinstance(node.value, (ast.List, ast.Tuple, ast.Set)):
                            for elt in node.value.elts:
                                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                    all_exports.add(elt.value)

        # Collect all loaded / used names (excluding import statements themselves)
        used_names: Set[str] = set(all_exports)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                used_names.add(node.id)
            elif isinstance(node, ast.Attribute):
                # e.g., os.path -> 'os'
                curr = node
                while isinstance(curr, ast.Attribute):
                    curr = curr.value
                if isinstance(curr, ast.Name):
                    used_names.add(curr.id)

        class ImportPruningRewriter(ast.NodeTransformer):
            def visit_Import(self, node: ast.Import) -> Optional[ast.Import]:
                surviving_aliases = []
                for alias in node.names:
                    bound_name = alias.asname or alias.name.split(".")[0]
                    if bound_name in used_names:
                        surviving_aliases.append(alias)
                    else:
                        mutations.append(
                            ASTMutationEntry(
                                mutation_type="PRUNED_UNUSED_IMPORT",
                                target_node=alias.name,
                                line_number=getattr(node, "lineno", None),
                                details=f"Pruned unreferenced import '{alias.name}' (bound as '{bound_name}')",
                            )
                        )
                if not surviving_aliases:
                    return None  # Drop whole statement
                node.names = surviving_aliases
                return node

            def visit_ImportFrom(self, node: ast.ImportFrom) -> Optional[ast.ImportFrom]:
                # Never prune __future__ imports
                if node.module == "__future__":
                    return node

                surviving_aliases = []
                for alias in node.names:
                    bound_name = alias.asname or alias.name
                    if bound_name in used_names:
                        surviving_aliases.append(alias)
                    else:
                        mutations.append(
                            ASTMutationEntry(
                                mutation_type="PRUNED_UNUSED_IMPORT",
                                target_node=f"{node.module}.{alias.name}",
                                line_number=getattr(node, "lineno", None),
                                details=f"Pruned unreferenced import '{alias.name}' from '{node.module}'",
                            )
                        )
                if not surviving_aliases:
                    return None  # Drop whole statement
                node.names = surviving_aliases
                return node

        rewritten_tree = ImportPruningRewriter().visit(tree)
        ast.fix_missing_locations(rewritten_tree)
        return rewritten_tree, mutations

    def _inject_annotations(
        self,
        tree: ast.AST,
        annotations_map: Dict[str, Dict[str, Any]],
    ) -> Tuple[ast.AST, List[ASTMutationEntry]]:
        """
        Injects type annotations into FunctionDef parameters and returns.
        Automatically injects missing typing module imports if needed.
        """
        mutations: List[ASTMutationEntry] = []
        needed_typing_imports: Set[str] = set()

        class AnnotationInjector(ast.NodeTransformer):
            def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
                return self._apply_function_annotations(node)

            def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
                return self._apply_function_annotations(node)

            def _apply_function_annotations(self, node):
                func_name = node.name
                func_spec = annotations_map.get(func_name)
                if not func_spec:
                    return node

                # 1. Parameter annotations
                args_spec = func_spec.get("args", {})
                for arg in node.args.args + node.args.posonlyargs + node.args.kwonlyargs:
                    if arg.arg in args_spec and arg.annotation is None:
                        type_str = args_spec[arg.arg]
                        try:
                            parsed_ann = ast.parse(type_str, mode="eval").body
                            arg.annotation = parsed_ann
                            mutations.append(
                                ASTMutationEntry(
                                    mutation_type="INJECTED_ARG_ANNOTATION",
                                    target_node=f"{func_name}.{arg.arg}",
                                    line_number=getattr(node, "lineno", None),
                                    details=f"Injected annotation '{type_str}' on argument '{arg.arg}'",
                                )
                            )
                            # Check for needed typing imports
                            for tname in COMMON_TYPING_NAMES:
                                if tname in type_str:
                                    needed_typing_imports.add(tname)
                        except Exception as e:
                            logger.warning("Could not parse annotation '%s': %s", type_str, e)

                # 2. Return annotation
                if "return" in func_spec and node.returns is None:
                    ret_str = func_spec["return"]
                    try:
                        parsed_ret = ast.parse(ret_str, mode="eval").body
                        node.returns = parsed_ret
                        mutations.append(
                            ASTMutationEntry(
                                mutation_type="INJECTED_RETURN_ANNOTATION",
                                target_node=func_name,
                                line_number=getattr(node, "lineno", None),
                                details=f"Injected return annotation '-> {ret_str}' on function '{func_name}'",
                            )
                        )
                        for tname in COMMON_TYPING_NAMES:
                            if tname in ret_str:
                                needed_typing_imports.add(tname)
                    except Exception as e:
                        logger.warning("Could not parse return annotation '%s': %s", ret_str, e)

                return node

        rewritten_tree = AnnotationInjector().visit(tree)

        # Inject missing typing imports at top of module if needed
        if needed_typing_imports:
            existing_typing: Set[str] = set()
            for node in ast.walk(rewritten_tree):
                if isinstance(node, ast.ImportFrom) and node.module == "typing":
                    for alias in node.names:
                        existing_typing.add(alias.name)

            to_import = sorted(list(needed_typing_imports - existing_typing))
            if to_import:
                typing_node = ast.ImportFrom(
                    module="typing",
                    names=[ast.alias(name=name, asname=None) for name in to_import],
                    level=0,
                )
                if isinstance(rewritten_tree, ast.Module):
                    # Place after any __future__ imports
                    insert_idx = 0
                    for i, stmt in enumerate(rewritten_tree.body):
                        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
                            insert_idx = i + 1
                    rewritten_tree.body.insert(insert_idx, typing_node)
                    mutations.append(
                        ASTMutationEntry(
                            mutation_type="INJECTED_TYPING_IMPORT",
                            target_node="typing",
                            line_number=1,
                            details=f"Injected typing import: {', '.join(to_import)}",
                        )
                    )

        ast.fix_missing_locations(rewritten_tree)
        return rewritten_tree, mutations

    def _migrate_signatures(
        self,
        tree: ast.AST,
        migrations: Dict[str, Dict[str, Any]],
    ) -> Tuple[ast.AST, List[ASTMutationEntry]]:
        """
        Migrates function names and parameter lists.
        """
        mutations: List[ASTMutationEntry] = []

        class SignatureMigrator(ast.NodeTransformer):
            def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
                return self._migrate(node)

            def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
                return self._migrate(node)

            def _migrate(self, node):
                spec = migrations.get(node.name)
                if not spec:
                    return node

                # Rename function
                if "rename_to" in spec:
                    old_name = node.name
                    node.name = spec["rename_to"]
                    mutations.append(
                        ASTMutationEntry(
                            mutation_type="MIGRATED_FUNCTION_NAME",
                            target_node=old_name,
                            line_number=getattr(node, "lineno", None),
                            details=f"Renamed function '{old_name}' -> '{node.name}'",
                        )
                    )

                # Rename arguments
                arg_renames = spec.get("rename_args", {})
                if arg_renames:
                    for arg in node.args.args + node.args.posonlyargs + node.args.kwonlyargs:
                        if arg.arg in arg_renames:
                            old_arg = arg.arg
                            arg.arg = arg_renames[old_arg]
                            mutations.append(
                                ASTMutationEntry(
                                    mutation_type="MIGRATED_ARG_NAME",
                                    target_node=f"{node.name}.{old_arg}",
                                    line_number=getattr(node, "lineno", None),
                                    details=f"Renamed parameter '{old_arg}' -> '{arg.arg}'",
                                )
                            )

                    # Also rewrite references to the renamed arguments in the function body
                    class BodyArgRewriter(ast.NodeTransformer):
                        def visit_Name(self, n: ast.Name) -> ast.Name:
                            if n.id in arg_renames:
                                n.id = arg_renames[n.id]
                            return n

                    node.body = [BodyArgRewriter().visit(stmt) for stmt in node.body]

                return node

        rewritten_tree = SignatureMigrator().visit(tree)
        ast.fix_missing_locations(rewritten_tree)
        return rewritten_tree, mutations


# Global singleton
ast_transformer = ASTTransformer()
