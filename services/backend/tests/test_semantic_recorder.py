"""
Tests for Phase 62-02: Deterministic Macro Action Schema & Semantic Recording Engine
Verifies:
- SemanticMacroStorage atomic SQLite CRUD
- SemanticRecorder interactive recording lifecycle
- Automatic UIA element fingerprint binding on click
- Fallback coordinates when no UIA control matches
- Guardian kill switch emergency halt (< 25ms SLA)
- ActionLog auditing per AGENTS.md Rule 2
"""

import os
import time
import pytest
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
from services.backend.automation.semantic_recorder import SemanticRecorder
from services.backend.automation.uia_inspector import UIAElementInspector
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

TEST_DB_PATH = os.path.abspath("services/backend/data/test_semantic_macros.db")


@pytest.fixture(autouse=True)
def setup_teardown():
    guardian.resume()
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass
    yield
    guardian.resume()
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass


def test_macro_storage_crud():
    """Verifies that SemanticMacroStorage saves, reads, lists, and deletes MacroDefinitions cleanly."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)

    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_CLICK,
        fallback_coords=(100, 200),
        step_label="Click Submit"
    )
    macro = MacroDefinition(
        name="daily_checkin",
        description="Daily checkin automation",
        steps=[step]
    )

    # 1. Save
    assert storage.save_macro(macro) is True

    # 2. Read by name
    retrieved = storage.get_macro_by_name("daily_checkin")
    assert retrieved is not None
    assert retrieved.name == "daily_checkin"
    assert len(retrieved.steps) == 1
    assert retrieved.steps[0].action_type == SemanticActionType.UIA_CLICK
    assert retrieved.steps[0].fallback_coords == (100, 200)

    # 3. List
    macros = storage.list_macros()
    assert len(macros) == 1
    assert macros[0]["name"] == "daily_checkin"

    # 4. Delete
    assert storage.delete_macro("daily_checkin") is True
    assert storage.get_macro_by_name("daily_checkin") is None


def test_semantic_recorder_start_and_stop_lifecycle():
    """Verifies recording session captures typing and hotkeys then persists to storage."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    recorder = SemanticRecorder(inspector=inspector, storage=storage)

    assert recorder.start_recording("editor_flow", "Write test notes") is True
    assert recorder.is_recording is True

    step1 = recorder.record_type_text("Hello world")
    assert step1 is not None
    assert step1.action_type == SemanticActionType.UIA_TYPE_TEXT

    step2 = recorder.record_key_combo("ctrl+s")
    assert step2 is not None
    assert step2.action_type == SemanticActionType.UIA_KEY_COMBO

    saved = recorder.stop_recording()
    assert saved is not None
    assert saved.name == "editor_flow"
    assert len(saved.steps) == 2
    assert recorder.is_recording is False

    # Verify persisted in storage
    db_macro = storage.get_macro_by_name("editor_flow")
    assert db_macro is not None
    assert len(db_macro.steps) == 2


def test_record_click_binds_uia_fingerprint():
    """Verifies click capture automatically binds the underlying UIA element anchor."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()

    mock_btn = UIAElementAnchor(
        automation_id="commit_button",
        name="Commit Staged",
        control_type="Button",
        class_name="GitButton",
        bounding_box=BoundingBox(left=200, top=300, right=320, bottom=340)
    )
    inspector.set_mock_mode(True, [mock_btn])

    recorder = SemanticRecorder(inspector=inspector, storage=storage)
    recorder.start_recording("git_commit_macro")

    step = recorder.record_click(250, 320)
    assert step is not None
    assert step.action_type == SemanticActionType.UIA_CLICK
    assert step.selector is not None
    assert step.selector.automation_id == "commit_button"
    assert step.selector.name == "Commit Staged"
    assert step.fallback_coords == (250, 320)

    saved = recorder.stop_recording()
    assert saved is not None
    assert saved.steps[0].selector.automation_id == "commit_button"


def test_record_click_fallback_when_no_uia_element():
    """Verifies click without a UIA control creates fallback coordinate step."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    inspector.set_mock_mode(True, [])  # No elements

    recorder = SemanticRecorder(inspector=inspector, storage=storage)
    recorder.start_recording("raw_click_macro")

    step = recorder.record_click(500, 600)
    assert step is not None
    assert step.selector is None
    assert step.fallback_coords == (500, 600)

    saved = recorder.stop_recording()
    assert saved is not None
    assert len(saved.steps) == 1


def test_guardian_halt_aborts_recording_session():
    """Verifies Guardian kill switch prevents recording start and halts in-progress steps."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    recorder = SemanticRecorder(inspector=inspector, storage=storage)

    recorder.start_recording("abort_test")
    assert recorder.is_recording is True

    t0 = time.perf_counter()
    guardian.trigger("Emergency halt during recording")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0

    assert halt_duration_ms < 25.0
    assert guardian.is_halted is True

    # Recording action must reject
    res = recorder.record_click(10, 10)
    assert res is None

    # Starting new recording while halted must reject
    recorder.abort()
    assert recorder.start_recording("another") is False


def test_action_log_auditing_for_recorder():
    """Verifies ActionLog records tool='semantic_recorder' entries."""
    storage = SemanticMacroStorage(db_path=TEST_DB_PATH)
    inspector = UIAElementInspector()
    recorder = SemanticRecorder(inspector=inspector, storage=storage)

    recorder.start_recording("audit_macro")
    recorder.record_type_text("test")
    recorder.stop_recording()

    entries = action_log.list_entries(limit=10)
    matching = [e for e in entries if e.get("tool") == "semantic_recorder"]
    assert len(matching) > 0
