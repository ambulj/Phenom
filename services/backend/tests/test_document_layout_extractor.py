"""
test_document_layout_extractor.py
Unit tests for Milestone 65 Phase 65-01: Document Spatial Layout & Bounding Box Extractor.
Verifies normalized bounding box extraction, Rule 8 anti-checkout barriers,
Guardian emergency halt SLA, and ActionLog privacy auditing.
"""

import pytest
import time
from typing import List, Dict, Any

from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    DocumentElementType,
    DocumentElementBox,
    PageLayout,
    DocumentSpatialMap,
)
from services.backend.spatial.document_layout_extractor import (
    DocumentLayoutExtractor,
    Rule8ViolationError,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


def test_spatial_schemas_validation():
    """Verify BoundingBox2D geometry, center calculations, and point inclusion."""
    bbox = BoundingBox2D(x=0.1, y=0.2, w=0.4, h=0.3)
    assert round(bbox.center_x, 2) == 0.3
    assert round(bbox.center_y, 2) == 0.35
    assert bbox.contains(0.2, 0.25) is True
    assert bbox.contains(0.05, 0.25) is False
    assert bbox.contains(0.2, 0.55) is False


def test_extract_layout_multi_element_and_page_breaks():
    """Verify layout extraction, element classification, and multi-page layout division."""
    sections = [
        {"type": "heading", "text": "Phenom Architecture Specification"},
        {"type": "paragraph", "text": "This document describes the spatial layout subsystem."},
        {"type": "table", "text": "Latency Benchmark Matrix", "rows": [["Op", "Latency"], ["OCR", "4ms"]]},
        {"type": "figure", "text": "System Diagram Chart"},
        {"type": "paragraph", "text": "Detailed operational protocols and safety interlocks follow below."},
        {"type": "paragraph", "text": "Additional extensive technical documentation exceeding vertical page bounds."},
        {"type": "signature_block", "text": "Approved by Sentinel Officer"},
    ]

    res = DocumentLayoutExtractor.extract_from_structured_content(
        document_id="doc-101",
        title="Phenom Technical Spec",
        doc_format="pdf",
        content_sections=sections,
    )

    assert isinstance(res, DocumentSpatialMap)
    assert res.document_id == "doc-101"
    assert res.total_elements_count == len(sections)
    assert res.page_count >= 1

    # Check element types
    types = [e.element_type for p in res.pages for e in p.elements]
    assert DocumentElementType.HEADING in types
    assert DocumentElementType.TABLE in types
    assert DocumentElementType.FIGURE in types
    assert DocumentElementType.SIGNATURE_BLOCK in types


def test_query_element_grounding():
    """Verify spatial grounding of document elements by text queries."""
    sections = [
        {"type": "heading", "text": "Executive Summary"},
        {"type": "paragraph", "text": "All operational metrics have achieved nominal performance."},
        {"type": "table", "text": "Financial Summary Table", "rows": [["Q1", "100"]]},
    ]
    spatial_map = DocumentLayoutExtractor.extract_from_structured_content(
        document_id="doc-102",
        title="Executive Report",
        doc_format="docx",
        content_sections=sections,
    )

    # Search for table
    matches = DocumentLayoutExtractor.find_elements_by_query(
        spatial_map,
        query="Financial Summary",
        element_type=DocumentElementType.TABLE,
    )
    assert len(matches) == 1
    assert matches[0].element_type == DocumentElementType.TABLE
    assert matches[0].bbox.w > 0.5


def test_rule_8_anti_checkout_barrier():
    """Verify Rule 8 barrier prevents processing documents or queries with payment/checkout directives."""
    # 1. Prohibited title
    with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
        DocumentLayoutExtractor.extract_from_structured_content(
            document_id="doc-checkout",
            title="Stripe Payment Checkout Portal",
            doc_format="pdf",
            content_sections=[{"type": "paragraph", "text": "Harmless text"}],
        )

    # 2. Prohibited section text
    with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
        DocumentLayoutExtractor.extract_from_structured_content(
            document_id="doc-card",
            title="Harmless Title",
            doc_format="pdf",
            content_sections=[{"type": "paragraph", "text": "Please enter your credit card CVV to proceed"}],
        )

    # 3. Prohibited query search
    clean_map = DocumentLayoutExtractor.extract_from_structured_content(
        document_id="doc-clean",
        title="Harmless Title",
        doc_format="pdf",
        content_sections=[{"type": "paragraph", "text": "Clean system text"}],
    )
    with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
        DocumentLayoutExtractor.find_elements_by_query(clean_map, query="process paypal payment")


def test_guardian_emergency_stop_halts_extraction():
    """Verify Guardian halt immediately blocks layout extraction and logs denial (< 25ms SLA)."""
    guardian.resume()
    try:
        t_start = time.perf_counter()
        guardian.trigger()
        halt_latency = (time.perf_counter() - t_start) * 1000.0
        assert halt_latency < 25.0

        with pytest.raises(RuntimeError, match="Guardian emergency stop engaged"):
            DocumentLayoutExtractor.extract_from_structured_content(
                document_id="doc-halted",
                title="System Report",
                doc_format="pdf",
                content_sections=[{"type": "paragraph", "text": "System operational"}],
            )

        # Verify action log recorded denial
        recent = action_log.list_entries(limit=10)
        denials = [a for a in recent if a.get("tool") == "document_layout_extractor"]
        assert len(denials) > 0
        assert denials[0].get("decision") == "denied"
    finally:
        guardian.resume()


def test_action_log_auditing_omits_raw_document_bodies():
    """Verify ActionLog records layout metadata while omitting full document text bodies (Rule 11)."""
    guardian.resume()
    sections = [
        {"type": "heading", "text": "Confidential Internal Audit"},
        {"type": "paragraph", "text": "Sensitive internal operational notes with confidential numbers."},
    ]

    res = DocumentLayoutExtractor.extract_from_structured_content(
        document_id="doc-audit",
        title="Audit Doc",
        doc_format="pdf",
        content_sections=sections,
    )
    assert res is not None

    recent = action_log.list_entries(limit=10)
    audited = [a for a in recent if a.get("tool") == "document_layout_extractor"]
    assert len(audited) > 0
    latest = audited[0]

    assert latest.get("decision") == "approved"
    # Verify raw text is never logged
    log_str = str(latest)
    assert "Sensitive internal operational notes" not in log_str


def test_layout_extraction_latency_sla():
    """Verify 20-section document layout extraction latency satisfies < 50ms SLA."""
    guardian.resume()
    sections = [
        {"type": "heading" if i % 5 == 0 else "paragraph", "text": f"Document element number {i} content text."}
        for i in range(20)
    ]

    times = []
    for _ in range(15):
        t0 = time.perf_counter()
        res = DocumentLayoutExtractor.extract_from_structured_content(
            document_id="doc-bench",
            title="Benchmark Document",
            doc_format="pdf",
            content_sections=sections,
        )
        dt = (time.perf_counter() - t0) * 1000.0
        times.append(dt)
        assert res.total_elements_count == 20

    avg_ms = sum(times) / len(times)
    assert avg_ms < 20.0, f"Average layout extraction latency {avg_ms:.2f}ms exceeded 20ms threshold"
