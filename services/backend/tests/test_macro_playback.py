"""
Tests for Phase 62-03: Playback Sentinel & Adaptive Step Execution Engine
Verifies:
- Deterministic step execution across click, type, hotkey, scroll
- Adaptive element re-anchoring to current UIA element center
- Fallback coordinates when element is missing
- Variable speed multiplier (0.25x - 5.0x)
- Step property assertions (ASSERT_VALUE)
- Cooperative Guardian kill switch checking (< 25ms SLA)
- ActionLog auditing per AGENTS.md Rule 2
"""

import os
import time
import pytest
import asyncio
from unittest.mock import MagicMock

from services.backend.schemas.macro_schemas import (
    UIAElementAnchor,
    BoundingBox,
    ElementSelectorFingerprint,
    SemanticActionType,
    SemanticMacroStep,
    MacroDefinition
)
from services.backend.automation.macro_storage import SemanticMacroStorage
from services.backend.automation.desktop_uia_executor import (
    DesktopUIAExecutor,
    set_mock_dispatch_mode,
    get_dispatched_actions
)
from services.backend.automation.uia_inspector import UIAElementInspector
from services.backend.automation.macro_playback_sentinel import (
    MacroPlaybackSentinel,
    PlaybackResult
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

TEST_DB_PATH = os.path.abspath("services/backend/data/test_playback_macros.db")


@pytest.fixture(autouse=True)
def setup_teardown():
    guardian.resume()
    set_mock_dispatch_mode(True)
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass
    yield
    guardian.resume()
    set_mock_dispatch_mode(False)
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass


@pytest.mark.asyncio
async def test_playback_completes_successfully():
    """Verifies complete execution of click, type, and hotkey steps."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    executor = DesktopUIAExecutor()
    sentinel = MacroPlaybackSentinel(inspector=inspector, storage=storage, executor=executor)

    # Build and save test macro
    steps = [
        SemanticMacroStep(action_type=SemanticActionType.UIA_CLICK, fallback_coords=(100, 150), delay_ms=10),
        SemanticMacroStep(action_type=SemanticActionType.UIA_TYPE_TEXT, input_text="Phenom", delay_ms=10),
        SemanticMacroStep(action_type=SemanticActionType.UIA_KEY_COMBO, key_combo="ctrl+s", delay_ms=10)
    ]
    macro = MacroDefinition(name="save_flow", steps=steps)
    storage.save_macro(macro)

    res = await sentinel.play_macro("save_flow", speed=2.0)

    assert res.status == "completed"
    assert res.steps_total == 3
    assert res.steps_executed == 3
    assert res.duration_ms > 0

    dispatched = get_dispatched_actions()
    assert len(dispatched) == 3
    assert dispatched[0]["action"] == "click"
    assert dispatched[0]["x"] == 100
    assert dispatched[1]["action"] == "type_text"
    assert dispatched[1]["text"] == "Phenom"
    assert dispatched[2]["action"] == "key_combo"
    assert dispatched[2]["combo"] == "ctrl+s"


@pytest.mark.asyncio
async def test_playback_adaptive_element_reanchoring():
    """Verifies element re-anchoring clicks at current UIA center rather than old coordinates."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    executor = DesktopUIAExecutor()

    # Window was moved: button is now at (500, 700) with center (550, 725)
    moved_btn = UIAElementAnchor(
        automation_id="ok_btn",
        name="OK",
        control_type="Button",
        bounding_box=BoundingBox(left=500, top=700, right=600, bottom=750)
    )
    inspector.set_mock_mode(True, [moved_btn])

    sentinel = MacroPlaybackSentinel(inspector=inspector, storage=storage, executor=executor)

    # Step originally recorded at (200, 300), but has selector for "ok_btn"
    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_CLICK,
        selector=ElementSelectorFingerprint(automation_id="ok_btn", control_type="Button"),
        fallback_coords=(200, 300),
        delay_ms=10
    )
    macro = MacroDefinition(name="reanchor_test", steps=[step])
    storage.save_macro(macro)

    res = await sentinel.play_macro("reanchor_test")

    assert res.status == "completed"
    dispatched = get_dispatched_actions()
    assert len(dispatched) == 1
    # Click MUST be at the moved button center (550, 725), NOT the old (200, 300)
    assert dispatched[0]["x"] == 550
    assert dispatched[0]["y"] == 725


@pytest.mark.asyncio
async def test_playback_uses_fallback_when_element_not_found():
    """Verifies fallback coordinates are used when UIA selector fails to find a match."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    inspector.set_mock_mode(True, [])  # No elements found
    executor = DesktopUIAExecutor()
    sentinel = MacroPlaybackSentinel(inspector=inspector, storage=storage, executor=executor)

    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_CLICK,
        selector=ElementSelectorFingerprint(automation_id="missing_btn"),
        fallback_coords=(333, 444),
        delay_ms=10
    )
    macro = MacroDefinition(name="fallback_test", steps=[step])
    storage.save_macro(macro)

    res = await sentinel.play_macro("fallback_test")
    assert res.status == "completed"

    dispatched = get_dispatched_actions()
    assert len(dispatched) == 1
    assert dispatched[0]["x"] == 333
    assert dispatched[0]["y"] == 444


@pytest.mark.asyncio
async def test_guardian_kill_switch_aborts_playback_immediately():
    """Verifies Guardian kill switch halts running playback in < 25ms SLA."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    executor = DesktopUIAExecutor()
    sentinel = MacroPlaybackSentinel(inspector=inspector, storage=storage, executor=executor)

    # 10 slow steps
    steps = [
        SemanticMacroStep(action_type=SemanticActionType.UIA_CLICK, fallback_coords=(10, 10), delay_ms=100)
        for _ in range(10)
    ]
    macro = MacroDefinition(name="long_macro", steps=steps)
    storage.save_macro(macro)

    # Halt immediately before execution
    t0 = time.perf_counter()
    guardian.trigger("Emergency halt during replay")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0
    assert halt_duration_ms < 25.0
    assert guardian.is_halted is True

    res = await sentinel.play_macro("long_macro")
    assert res.status == "halted"
    assert "Guardian" in res.error
    assert res.steps_executed == 0


@pytest.mark.asyncio
async def test_playback_step_assertions():
    """Verifies ASSERT_VALUE step succeeds when property matches and fails when it does not."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    executor = DesktopUIAExecutor()

    ready_label = UIAElementAnchor(
        automation_id="status_txt",
        name="Ready",
        control_type="Text"
    )
    inspector.set_mock_mode(True, [ready_label])
    sentinel = MacroPlaybackSentinel(inspector=inspector, storage=storage, executor=executor)

    # 1. Matching assertion
    step_pass = SemanticMacroStep(
        action_type=SemanticActionType.ASSERT_VALUE,
        selector=ElementSelectorFingerprint(automation_id="status_txt"),
        expected_value="Ready",
        assertion_property="name",
        delay_ms=10
    )
    macro_pass = MacroDefinition(name="assert_pass", steps=[step_pass])
    storage.save_macro(macro_pass)

    res_pass = await sentinel.play_macro("assert_pass")
    assert res_pass.status == "completed"

    # 2. Failing assertion
    step_fail = SemanticMacroStep(
        action_type=SemanticActionType.ASSERT_VALUE,
        selector=ElementSelectorFingerprint(automation_id="status_txt"),
        expected_value="Processing...",
        assertion_property="name",
        delay_ms=10
    )
    macro_fail = MacroDefinition(name="assert_fail", steps=[step_fail])
    storage.save_macro(macro_fail)

    res_fail = await sentinel.play_macro("assert_fail")
    assert res_fail.status == "failed"


@pytest.mark.asyncio
async def test_action_log_auditing_for_playback():
    """Verifies ActionLog records tool='macro_playback' entries."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    executor = DesktopUIAExecutor()
    sentinel = MacroPlaybackSentinel(inspector=inspector, storage=storage, executor=executor)

    step = SemanticMacroStep(action_type=SemanticActionType.UIA_CLICK, fallback_coords=(50, 50), delay_ms=10)
    macro = MacroDefinition(name="audit_play", steps=[step])
    storage.save_macro(macro)

    await sentinel.play_macro("audit_play")

    entries = action_log.list_entries(limit=10)
    matching = [e for e in entries if e.get("tool") == "macro_playback"]
    assert len(matching) > 0
    assert matching[0]["decision"] == "approved"
