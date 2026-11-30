"""
Verification Suite for Phase 61-01: Workspace Context Observer & Semantic Delta Engine
Tests:
- Copilot Pydantic schemas validation
- Foreground workspace observation latency SLA (< 50ms)
- Application category classification and document hint parsing
- Semantic delta detection and 5-second stabilization debouncing
- Guardian kill switch emergency halt SLA (< 25ms)
"""

import time
import pytest
from typing import Optional

from services.backend.schemas.copilot_schemas import (
    WorkspaceContext,
    WorkspaceCategory,
    ContextTransitionEvent,
    DeltaType,
    ProactiveSuggestion
)
from services.backend.copilot.workspace_observer import WorkspaceObserver
from services.backend.copilot.delta_detector import SemanticDeltaDetector
from services.backend.safety.guardian import guardian


@pytest.fixture(autouse=True)
def clean_guardian():
    guardian.resume()
    yield
    guardian.resume()


def test_copilot_schemas_serialization():
    """Verifies that WorkspaceContext, ContextTransitionEvent, and ProactiveSuggestion serialize cleanly."""
    ctx = WorkspaceContext(
        window_title="server.py - Visual Studio Code",
        process_name="code.exe",
        process_id=4096,
        document_path="server.py",
        category=WorkspaceCategory.CODING,
        timestamp=time.time()
    )
    assert ctx.process_name == "code.exe"
    assert ctx.category == WorkspaceCategory.CODING

    evt = ContextTransitionEvent(
        event_id="evt-001",
        previous_context=None,
        current_context=ctx,
        delta_type=DeltaType.WINDOW_SWITCH,
        stabilized_after_sec=5.2,
        timestamp=time.time()
    )
    assert evt.stabilized_after_sec == 5.2
    assert evt.current_context.document_path == "server.py"

    sug = ProactiveSuggestion(
        suggestion_id="sug-001",
        trigger_event_id="evt-001",
        category=WorkspaceCategory.CODING,
        goal_title="Run test suite",
        goal_prompt="Run pytest across workspace",
        confidence=0.88,
        proposed_tools=["run_command"]
    )
    assert sug.confidence == 0.88
    assert sug.proposed_tools == ["run_command"]


def test_workspace_observer_polling_and_latency():
    """Verifies that polling foreground context executes with sub-50ms latency SLA."""
    obs = WorkspaceObserver()
    t0 = time.perf_counter()
    ctx = obs.get_foreground_context()
    latency_ms = (time.perf_counter() - t0) * 1000.0

    assert latency_ms < 50.0  # Sub-50ms hard SLA
    assert isinstance(ctx, WorkspaceContext)
    assert ctx.process_id >= 0
    assert isinstance(ctx.category, WorkspaceCategory)


def test_workspace_observer_category_classification():
    """Verifies classification across IDEs, finance apps, browsers, documents, and terminals."""
    obs = WorkspaceObserver()

    assert obs.classify_category("code.exe", "index.ts - Code") == WorkspaceCategory.CODING
    assert obs.classify_category("cursor.exe", "agent.py - Cursor") == WorkspaceCategory.CODING
    assert obs.classify_category("excel.exe", "Financial_Model.xlsx") == WorkspaceCategory.FINANCE
    assert obs.classify_category("chrome.exe", "GitHub - PR #40") == WorkspaceCategory.BROWSER
    assert obs.classify_category("winword.exe", "Quarterly_Memo.docx") == WorkspaceCategory.DOCUMENT
    assert obs.classify_category("powershell.exe", "Administrator: Windows PowerShell") == WorkspaceCategory.TERMINAL
    assert obs.classify_category("notepad.exe", "notes.txt") == WorkspaceCategory.DOCUMENT
    assert obs.classify_category("random_app.exe", "Miscellaneous Window") == WorkspaceCategory.GENERAL


def test_workspace_observer_document_hint_extraction():
    """Verifies extraction of active document filename hints from window titles."""
    obs = WorkspaceObserver()

    assert obs.extract_document_hint("test_orchestrator.py - Visual Studio Code", "code.exe") == "test_orchestrator.py"
    assert obs.extract_document_hint("BalanceSheet_2026.xlsx - Excel", "excel.exe") == "BalanceSheet_2026.xlsx"
    assert obs.extract_document_hint("Phenom_Proposal.pdf - Adobe Acrobat", "acrobat.exe") == "Phenom_Proposal.pdf"


def test_delta_detector_initial_baseline_emission():
    """Verifies that the very first observed context emits a baseline event."""
    detector = SemanticDeltaDetector(debounce_sec=5.0)

    ctx1 = WorkspaceContext(
        window_title="test.py - Code",
        process_name="code.exe",
        process_id=1001,
        category=WorkspaceCategory.CODING,
        timestamp=10.0
    )

    evt = detector.process_sample(ctx1, now=10.0)
    assert evt is not None
    assert evt.previous_context is None
    assert evt.current_context.process_name == "code.exe"
    assert evt.stabilized_after_sec == 0.0


def test_delta_detector_debounce_suppresses_rapid_switching():
    """Verifies that rapid window switching within the 5-second debounce window emits zero events."""
    detector = SemanticDeltaDetector(debounce_sec=5.0)

    # Initial baseline
    ctx_base = WorkspaceContext(window_title="Baseline", process_name="code.exe", process_id=1, category=WorkspaceCategory.CODING)
    detector.process_sample(ctx_base, now=0.0)

    # Fast flip 1 at t=1.0s (Chrome)
    ctx_chrome = WorkspaceContext(window_title="Web Search", process_name="chrome.exe", process_id=2, category=WorkspaceCategory.BROWSER)
    evt1 = detector.process_sample(ctx_chrome, now=1.0)
    assert evt1 is None

    # Fast flip 2 at t=2.5s (Excel)
    ctx_excel = WorkspaceContext(window_title="Finances", process_name="excel.exe", process_id=3, category=WorkspaceCategory.FINANCE)
    evt2 = detector.process_sample(ctx_excel, now=2.5)
    assert evt2 is None

    # Fast flip 3 at t=4.0s (Back to Chrome)
    evt3 = detector.process_sample(ctx_chrome, now=4.0)
    assert evt3 is None

    # Holding Chrome until t=8.0s (only 4s since t=4.0s) -> still suppressed (< 5.0s)
    evt4 = detector.process_sample(ctx_chrome, now=8.0)
    assert evt4 is None


def test_delta_detector_stabilization_emission():
    """Verifies that holding a new context for >= 5 seconds emits a stabilized transition event."""
    detector = SemanticDeltaDetector(debounce_sec=5.0)

    # Baseline at t=0
    ctx_code = WorkspaceContext(window_title="app.py", process_name="code.exe", process_id=1, category=WorkspaceCategory.CODING)
    detector.process_sample(ctx_code, now=0.0)

    # Switch to Excel at t=10.0s
    ctx_excel = WorkspaceContext(
        window_title="Invoices.xlsx - Excel",
        process_name="excel.exe",
        process_id=2,
        document_path="Invoices.xlsx",
        category=WorkspaceCategory.FINANCE
    )
    res_start = detector.process_sample(ctx_excel, now=10.0)
    assert res_start is None  # Candidate started

    # Still holding Excel at t=12.0s (2s elapsed)
    assert detector.process_sample(ctx_excel, now=12.0) is None

    # Holding Excel at t=15.1s (5.1s elapsed >= 5.0s debounce) -> STABILIZED!
    evt_stable = detector.process_sample(ctx_excel, now=15.1)
    assert evt_stable is not None
    assert evt_stable.previous_context.process_name == "code.exe"
    assert evt_stable.current_context.process_name == "excel.exe"
    assert evt_stable.delta_type == DeltaType.CATEGORY_SHIFT
    assert evt_stable.stabilized_after_sec >= 5.0


def test_guardian_kill_switch_halts_observer_and_detector():
    """Verifies that Guardian halt halts the observer and purges the delta detector (< 25ms SLA)."""
    obs = WorkspaceObserver()
    detector = SemanticDeltaDetector(debounce_sec=5.0)

    # Prime detector
    ctx = WorkspaceContext(window_title="test", process_name="code.exe", process_id=1)
    detector.process_sample(ctx, now=1.0)

    # Trigger E-Stop
    t0 = time.perf_counter()
    guardian.trigger("Emergency halt during observation")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0
    assert halt_duration_ms < 25.0
    assert guardian.is_halted is True

    # Observer returns Guardian Halted
    fg_ctx = obs.get_foreground_context()
    assert fg_ctx.process_name == "guardian"
    assert fg_ctx.window_title == "Guardian Halted"

    # Detector rejects processing and resets
    evt = detector.process_sample(ctx, now=10.0)
    assert evt is None
    assert detector.current_stable_context is None
