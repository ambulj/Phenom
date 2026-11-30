"""
Tests for Phase 62-04: Variable Parameterization & Dynamic Macro Templates
Verifies:
- Dynamic variable interpolation ({{param}}) into selectors and input text
- Schema validation, required parameters, and default fallbacks
- Tier 1 execute_semantic_macro tool registration & preview generator
- Full execution of parameterized macros via tool interface
- ReAct Goal Orchestrator integration
- Guardian emergency halt SLA (< 25ms)
"""

import os
import time
import pytest
import asyncio
from unittest.mock import MagicMock

from services.backend.schemas.macro_schemas import (
    SemanticActionType,
    SemanticMacroStep,
    MacroParameterDefinition,
    MacroDefinition,
    ElementSelectorFingerprint
)
from services.backend.automation.macro_template_engine import (
    MacroTemplateEngine,
    macro_template_engine,
    MacroParameterError
)
from services.backend.automation.macro_storage import macro_storage
from services.backend.automation.desktop_uia_executor import set_mock_dispatch_mode, get_dispatched_actions
from services.backend.tools.macro_orchestrator_tool import execute_semantic_macro
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.engine import safety_engine


@pytest.fixture(autouse=True)
def setup_teardown():
    guardian.resume()
    set_mock_dispatch_mode(True)
    yield
    guardian.resume()
    set_mock_dispatch_mode(False)


def test_variable_interpolation_in_steps():
    """Verifies that {{param}} placeholders are cleanly replaced in step fields."""
    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_TYPE_TEXT,
        input_text="Search for {{query}} in repository",
        step_label="Query: {{query}}"
    )
    pdef = MacroParameterDefinition(name="query", type="string", required=True)
    macro = MacroDefinition(name="search_template", parameters=[pdef], steps=[step])

    inst = macro_template_engine.instantiate_macro(macro, {"query": "AI Assistant"})
    assert inst.steps[0].input_text == "Search for AI Assistant in repository"
    assert inst.steps[0].step_label == "Query: AI Assistant"


def test_parameter_schema_validation_and_defaults():
    """Verifies missing required parameters raise MacroParameterError and defaults are applied."""
    p_req = MacroParameterDefinition(name="file_name", type="string", required=True)
    p_opt = MacroParameterDefinition(name="count", type="int", default_value=10, required=False)

    macro = MacroDefinition(name="schema_test", parameters=[p_req, p_opt], steps=[])

    # 1. Missing required parameter
    with pytest.raises(MacroParameterError) as exc:
        macro_template_engine.validate_and_resolve_params(macro.parameters, {})
    assert "Missing required parameter 'file_name'" in str(exc.value)

    # 2. Provided required, default applied for optional
    resolved = macro_template_engine.validate_and_resolve_params(macro.parameters, {"file_name": "report.pdf"})
    assert resolved["file_name"] == "report.pdf"
    assert resolved["count"] == 10


def test_execute_semantic_macro_tool_registration():
    """Verifies that execute_semantic_macro is registered as Tier 1 with preview."""
    tool_def = registry.get("execute_semantic_macro")
    assert tool_def is not None
    assert tool_def.tier == 1
    assert "semantic desktop GUI macro" in tool_def.description

    preview = tool_def.generate_preview({"name": "backup_files", "params": {"dest": "D:/"}})
    assert "backup_files" in preview
    assert "dest" in preview


@pytest.mark.asyncio
async def test_execute_semantic_macro_execution_success():
    """Verifies full tool execution of a parameterized macro."""
    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_TYPE_TEXT,
        input_text="Commit message: {{msg}}",
        delay_ms=10
    )
    pdef = MacroParameterDefinition(name="msg", required=True)
    macro = MacroDefinition(name="git_commit_tool_test", parameters=[pdef], steps=[step])
    macro_storage.save_macro(macro)

    res = await execute_semantic_macro("git_commit_tool_test", params={"msg": "Refactor router"})
    assert res["status"] == "completed"
    assert res["steps_executed"] == 1

    dispatched = get_dispatched_actions()
    assert len(dispatched) == 1
    assert dispatched[0]["action"] == "type_text"
    assert dispatched[0]["text"] == "Commit message: Refactor router"


@pytest.mark.asyncio
async def test_guardian_kill_switch_blocks_orchestrator_tool():
    """Verifies Guardian kill switch blocks macro tool execution in < 25ms SLA."""
    t0 = time.perf_counter()
    guardian.trigger("Emergency halt during macro tool call")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0
    assert halt_duration_ms < 25.0
    assert guardian.is_halted is True

    res = await execute_semantic_macro("any_macro")
    assert res["status"] == "halted"
    assert res["error"] == "GUARDIAN_HALTED"


@pytest.mark.asyncio
async def test_react_orchestrator_safety_execution():
    """Verifies that execute_semantic_macro executes via SafetyExecutionEngine."""
    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_KEY_COMBO,
        key_combo="ctrl+shift+p",
        delay_ms=10
    )
    macro = MacroDefinition(name="command_palette_test", steps=[step])
    macro_storage.save_macro(macro)

    tool_def = registry.get("execute_semantic_macro")
    assert tool_def is not None
    tool_fn = tool_def.handler_fn
    res = await tool_fn(name="command_palette_test")
    assert res["status"] == "completed"
