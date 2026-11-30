"""
Phenom Semantic Macro Orchestration Tool
Registers Tier 1 execute_semantic_macro tool with the Safety Registry,
enabling autonomous ReAct goals and voice commands to invoke parameterized macros safely.
"""

from __future__ import annotations

import time
import logging
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.automation.macro_storage import macro_storage
from services.backend.automation.macro_template_engine import macro_template_engine, MacroParameterError
from services.backend.automation.macro_playback_sentinel import macro_playback_sentinel

logger = logging.getLogger(__name__)


class ExecuteSemanticMacroArgs(BaseModel):
    """Arguments for executing a semantic macro."""
    name: str = Field(description="Unique name of the saved semantic macro to execute")
    params: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Dictionary of dynamic template parameters (e.g. {'query': 'Phenom', 'path': 'docs'})")
    speed: float = Field(default=1.0, ge=0.25, le=5.0, description="Playback speed multiplier (1.0 = normal, 2.0 = 2x speed)")


def _preview_execute_macro(args: Dict[str, Any]) -> str:
    name = args.get("name", "unnamed_macro")
    params = args.get("params") or {}
    param_summary = f" with {len(params)} parameters ({list(params.keys())})" if params else ""
    return f"Execute semantic desktop macro '{name}'{param_summary}"


@registry.register(
    name="execute_semantic_macro",
    tier=1,
    description="Executes a saved semantic desktop GUI macro with optional dynamic parameters and adaptive UIA element anchoring.",
    args_schema=ExecuteSemanticMacroArgs,
    preview_fn=_preview_execute_macro
)
async def execute_semantic_macro(
    name: str,
    params: Optional[Dict[str, Any]] = None,
    speed: float = 1.0
) -> Dict[str, Any]:
    """Executes a parameterized semantic macro under continuous Guardian protection."""
    # 1. Guardian Check (< 25ms SLA)
    if guardian.is_halted:
        action_log.log_action(
            tool="execute_semantic_macro",
            tier=1,
            args={"name": name, "error": "Guardian kill switch is active"},
            decision="denied",
            result_status="FAILED",
            source="tool"
        )
        return {
            "status": "halted",
            "error": "GUARDIAN_HALTED",
            "message": "Cannot execute macro: Guardian kill switch is active."
        }

    norm_name = name.lower().strip().replace(" ", "_")
    macro = macro_storage.get_macro_by_name(norm_name)
    if not macro:
        return {
            "status": "not_found",
            "error": "MACRO_NOT_FOUND",
            "message": f"Semantic macro '{name}' not found in storage."
        }

    # 2. Template Parameter Interpolation
    try:
        instantiated_macro = macro_template_engine.instantiate_macro(macro, params)
    except MacroParameterError as pe:
        return {
            "status": "error",
            "error": "PARAMETER_ERROR",
            "message": str(pe)
        }

    # 3. Temporary storage registration of instantiated macro for sentinel execution
    temp_name = f"__temp_{norm_name}_{int(time.time() * 1000)}"
    instantiated_macro.name = temp_name
    macro_storage.save_macro(instantiated_macro)

    try:
        res = await macro_playback_sentinel.play_macro(temp_name, speed=speed)
        return {
            "status": res.status,
            "macro_name": name,
            "steps_total": res.steps_total,
            "steps_executed": res.steps_executed,
            "duration_ms": res.duration_ms,
            "error": res.error
        }
    finally:
        macro_storage.delete_macro(temp_name)
