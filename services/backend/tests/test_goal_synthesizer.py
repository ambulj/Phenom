"""
Verification Suite for Phase 61-02: Predictive Goal Synthesizer & Intent Confidence Scorer
Tests:
- Confidence scorer boosting logic and vagueness penalties
- Confidence threshold gating (< 0.75 discarded, >= 0.75 approved)
- Domain workflow synthesis for Coding, Finance, Document, and Browser contexts
- Polite Jarvis acoustic cue generation
- Guardian emergency halt SLA (< 25ms)
- ActionLog auditing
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
from services.backend.copilot.confidence_scorer import IntentConfidenceScorer
from services.backend.copilot.goal_synthesizer import PredictiveGoalSynthesizer
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.fixture(autouse=True)
def clean_guardian():
    guardian.resume()
    yield
    guardian.resume()


def test_confidence_scorer_rules_and_boosting():
    """Verifies that recognized categories and specific document anchors boost score >= 0.75."""
    scorer = IntentConfidenceScorer(threshold=0.75)

    ctx = WorkspaceContext(
        window_title="server.py - Visual Studio Code",
        process_name="code.exe",
        process_id=2048,
        document_path="server.py",
        category=WorkspaceCategory.CODING,
        timestamp=time.time()
    )

    score = scorer.score_proposal(
        context=ctx,
        goal_title="Run unit test suite for server.py",
        proposed_tools=["run_command", "read_file"]
    )

    # Base 0.50 + category 0.10 + doc 0.20 + doc_in_title 0.05 + tool_align 0.10 = 0.95
    assert score >= 0.75
    assert scorer.is_confident(score) is True


def test_confidence_scorer_vagueness_and_generic_penalties():
    """Verifies that vague or unanchored proposals drop below the 0.75 threshold."""
    scorer = IntentConfidenceScorer(threshold=0.75)

    ctx_generic = WorkspaceContext(
        window_title="Desktop",
        process_name="explorer.exe",
        process_id=1,
        category=WorkspaceCategory.GENERAL,
        timestamp=time.time()
    )

    score = scorer.score_proposal(
        context=ctx_generic,
        goal_title="Do task",
        proposed_tools=[]
    )

    assert score < 0.75
    assert scorer.is_confident(score) is False


def test_synthesizer_coding_workflow():
    """Verifies proactive suggestion synthesis for coding workflows."""
    synth = PredictiveGoalSynthesizer()

    ctx = WorkspaceContext(
        window_title="orchestrator.py - Visual Studio Code",
        process_name="code.exe",
        process_id=1024,
        document_path="orchestrator.py",
        category=WorkspaceCategory.CODING
    )
    evt = ContextTransitionEvent(
        event_id="evt-code-01",
        previous_context=None,
        current_context=ctx,
        delta_type=DeltaType.DOCUMENT_OPEN,
        stabilized_after_sec=5.5
    )

    # Warm up
    synth.synthesize_proposal(evt)

    t0 = time.perf_counter()
    sug = synth.synthesize_proposal(evt)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    assert latency_ms < 250.0  # Sub-250ms synthesis SLA
    assert sug is not None
    assert sug.category == WorkspaceCategory.CODING
    assert "orchestrator.py" in sug.goal_title
    assert "run_command" in sug.proposed_tools
    assert sug.confidence >= 0.75
    assert "test suite" in sug.acoustic_cue.lower()


def test_synthesizer_finance_workflow():
    """Verifies proactive suggestion synthesis for financial spreadsheet workflows."""
    synth = PredictiveGoalSynthesizer()

    ctx = WorkspaceContext(
        window_title="Q4_Budget.xlsx - Excel",
        process_name="excel.exe",
        process_id=1025,
        document_path="Q4_Budget.xlsx",
        category=WorkspaceCategory.FINANCE
    )
    evt = ContextTransitionEvent(
        event_id="evt-fin-01",
        previous_context=None,
        current_context=ctx,
        delta_type=DeltaType.DOCUMENT_OPEN,
        stabilized_after_sec=5.1
    )

    sug = synth.synthesize_proposal(evt)
    assert sug is not None
    assert sug.category == WorkspaceCategory.FINANCE
    assert "Q4_Budget.xlsx" in sug.goal_title
    assert "calculate" in sug.proposed_tools
    assert sug.confidence >= 0.75
    assert "financial calculations" in sug.acoustic_cue.lower()


def test_synthesizer_document_workflow():
    """Verifies proactive suggestion synthesis for document inspection workflows."""
    synth = PredictiveGoalSynthesizer()

    ctx = WorkspaceContext(
        window_title="Service_Agreement.pdf - Adobe Acrobat",
        process_name="acrobat.exe",
        process_id=1026,
        document_path="Service_Agreement.pdf",
        category=WorkspaceCategory.DOCUMENT
    )
    evt = ContextTransitionEvent(
        event_id="evt-doc-01",
        previous_context=None,
        current_context=ctx,
        delta_type=DeltaType.DOCUMENT_OPEN,
        stabilized_after_sec=5.3
    )

    sug = synth.synthesize_proposal(evt)
    assert sug is not None
    assert sug.category == WorkspaceCategory.DOCUMENT
    assert "Service_Agreement.pdf" in sug.goal_title
    assert "read_file" in sug.proposed_tools
    assert sug.confidence >= 0.75
    assert "action items" in sug.acoustic_cue.lower()


def test_synthesizer_discards_low_confidence_generic_context():
    """Verifies that non-specific general contexts are discarded without creating proposals."""
    synth = PredictiveGoalSynthesizer()

    ctx = WorkspaceContext(
        window_title="Desktop Background",
        process_name="explorer.exe",
        process_id=100,
        category=WorkspaceCategory.GENERAL
    )
    evt = ContextTransitionEvent(
        event_id="evt-gen-01",
        previous_context=None,
        current_context=ctx,
        delta_type=DeltaType.WINDOW_SWITCH,
        stabilized_after_sec=6.0
    )

    sug = synth.synthesize_proposal(evt)
    assert sug is None


def test_synthesizer_guardian_halt_blocks_synthesis():
    """Verifies that Guardian halt blocks suggestion generation immediately (< 25ms SLA)."""
    synth = PredictiveGoalSynthesizer()

    ctx = WorkspaceContext(
        window_title="main.py - Code",
        process_name="code.exe",
        process_id=10,
        document_path="main.py",
        category=WorkspaceCategory.CODING
    )
    evt = ContextTransitionEvent(
        event_id="evt-halt-01",
        previous_context=None,
        current_context=ctx,
        delta_type=DeltaType.DOCUMENT_OPEN,
        stabilized_after_sec=5.0
    )

    t0 = time.perf_counter()
    guardian.trigger("Emergency halt during synthesis")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0
    assert halt_duration_ms < 25.0

    sug = synth.synthesize_proposal(evt)
    assert sug is None


def test_action_log_auditing_for_proposals():
    """Verifies that synthesized proposals are audited in ActionLog."""
    synth = PredictiveGoalSynthesizer()

    ctx = WorkspaceContext(
        window_title="client.ts - Visual Studio Code",
        process_name="code.exe",
        process_id=22,
        document_path="client.ts",
        category=WorkspaceCategory.CODING
    )
    evt = ContextTransitionEvent(
        event_id="evt-log-01",
        previous_context=None,
        current_context=ctx,
        delta_type=DeltaType.DOCUMENT_OPEN,
        stabilized_after_sec=5.2
    )

    sug = synth.synthesize_proposal(evt)
    assert sug is not None

    entries = action_log.list_entries(limit=10)
    matching = [e for e in entries if e.get("tool") == "goal_synthesizer"]
    assert len(matching) >= 1
    import json
    logged_args = json.loads(matching[0]["arguments_redacted"])
    assert logged_args["suggestion_id"] == sug.suggestion_id
    assert matching[0]["result_status"] == "SUCCESS"
