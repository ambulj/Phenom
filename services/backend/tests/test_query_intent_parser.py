"""Unit tests for Natural Language Query Intent Parser & Expansion (Phase 54-04)."""

import time
import pytest

from services.backend.safety.registry import registry
from services.backend.schemas.deep_search import DocumentType, IndexableDocument
from services.backend.search.hybrid_search_core import HybridSearchCore
from services.backend.search.query_expander import LocalQueryExpander
from services.backend.search.query_intent_parser import QueryIntentParser
import services.backend.tools.search_query_tools as query_tools


def test_explicit_operator_extraction():
    """Verify parsing of explicit operators: type:, ext:, in:, tag:, after:, before:."""
    raw = "type:code ext:py in:services/backend tag:safety after:2026-01-01 before:2026-12-31 guardian emergency"
    intent = QueryIntentParser.parse_intent(raw)

    assert intent.doc_types == [DocumentType.CODE]
    assert intent.extensions == ["py"]
    assert intent.path_pattern == "services/backend"
    assert intent.tags == ["safety"]
    assert intent.min_mtime is not None
    assert intent.max_mtime is not None
    assert "guardian emergency" in intent.cleaned_keywords
    assert "type:" not in intent.cleaned_keywords
    assert "ext:" not in intent.cleaned_keywords
    assert "after:" not in intent.cleaned_keywords


def test_natural_language_phrase_parsing():
    """Verify natural language inferred types: python files, notes, screenshots."""
    # 1. Python files
    q1 = "find python files about consensus quorum"
    intent1 = QueryIntentParser.parse_intent(q1)
    assert intent1.doc_types == [DocumentType.CODE]
    assert "py" in intent1.extensions
    assert "consensus quorum" in intent1.cleaned_keywords
    assert "python" not in intent1.cleaned_keywords

    # 2. Markdown notes
    q2 = "show me notes on quantum superposition"
    intent2 = QueryIntentParser.parse_intent(q2)
    assert intent2.doc_types == [DocumentType.NOTE]
    assert "quantum superposition" in intent2.cleaned_keywords

    # 3. Desktop screenshots
    q3 = "where is the screenshot from earlier"
    intent3 = QueryIntentParser.parse_intent(q3)
    assert intent3.doc_types == [DocumentType.PHOTO]
    assert "screenshot" in intent3.tags


def test_natural_language_temporal_parsing():
    """Verify relative time phrases: today, yesterday, this week."""
    intent_today = QueryIntentParser.parse_intent("files modified today")
    assert intent_today.min_mtime is not None
    assert intent_today.min_mtime > 0

    intent_week = QueryIntentParser.parse_intent("notes created this week")
    assert intent_week.min_mtime is not None
    now = time.time()
    assert (now - intent_week.min_mtime) <= (8 * 86400.0)


def test_local_query_expansion():
    """Verify local domain thesaurus expands engineering concepts without cloud leakage."""
    expansions_bug = LocalQueryExpander.expand_query("bug")
    assert any(syn in expansions_bug for syn in ("issue", "error", "defect", "failure"))

    expansions_guardian = LocalQueryExpander.expand_query("kill switch")
    assert any(syn in expansions_guardian for syn in ("guardian", "emergency", "halt"))

    expanded_str = LocalQueryExpander.synthesize_expanded_query("bug in auth", max_expansions=3)
    assert "bug in auth" in expanded_str
    assert len(expanded_str.split()) > 3


def test_end_to_end_execute_plan():
    """Verify full end-to-end intent parsing, facet filtering, and search execution."""
    core = HybridSearchCore(vector_dim=128)

    doc_code = IndexableDocument(
        doc_id="code_mod",
        path="services/backend/guardian.py",
        title="guardian.py",
        content="Guardian kill switch sub-25ms SLA emergency halt.",
        doc_type=DocumentType.CODE,
        mtime=time.time(),
        tags=["safety", "py"],
    )
    doc_note = IndexableDocument(
        doc_id="note_mod",
        path="vault/meeting.md",
        title="meeting.md",
        content="General meeting discussing product timeline and goals.",
        doc_type=DocumentType.NOTE,
        mtime=time.time(),
        tags=["note"],
    )
    core.add_documents_batch([doc_code, doc_note])

    # Search for python code
    plan = QueryIntentParser.execute_plan(
        "find python files about kill switch emergency", search_core=core
    )

    assert plan.total_results >= 1
    assert plan.results[0].doc_id == "code_mod"
    assert plan.intent.doc_types == [DocumentType.CODE]
    assert plan.execution_time_ms < 50.0  # under SLA


def test_registered_search_query_tools():
    """Verify tool registration and Tier levels for Phase 54-04 tools."""
    tool_exec = registry.get("parse_and_execute_deep_search")
    tool_explain = registry.get("explain_search_query_plan")

    assert tool_exec is not None
    assert tool_exec.tier == 0

    assert tool_explain is not None
    assert tool_explain.tier == 0

    # Test explain tool
    explain_res = tool_explain.handler_fn(query="find python files modified today about ast refactor")
    assert "intent" in explain_res
    assert explain_res["intent"]["doc_types"] == ["CODE"]

    # Test execute tool
    exec_res = tool_exec.handler_fn(query="type:code guardian")
    assert "total_results" in exec_res
    assert "execution_time_ms" in exec_res
