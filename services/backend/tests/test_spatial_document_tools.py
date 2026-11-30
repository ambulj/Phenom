"""
test_spatial_document_tools.py
Unit tests for Milestone 65 Phase 65-04: Tier 0/1 Visual Document Tools & Safety Registry Integration.
Verifies tool registration, human previews, execution, Rule 8 barriers, Guardian halt SLA, and ActionLog auditing.
"""

import pytest
import time
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    DocumentElementType,
    AnnotationType,
)
from services.backend.spatial.document_layout_extractor import DocumentLayoutExtractor, Rule8ViolationError
from services.backend.tools.spatial_document_tools import (
    get_document_spatial_layout,
    ground_document_element,
    annotate_visual_document,
    redact_document_region,
    register_document_spatial_map,
    clear_document_cache,
    _preview_annotate_document,
    _preview_redact_document,
    _preview_get_document_spatial_layout,
    _preview_ground_document_element,
)


@pytest.fixture(autouse=True)
def setup_teardown_workspace():
    guardian.resume()
    clear_document_cache()
    # Populate a test document
    sections = [
        {"type": "heading", "text": "Annual Strategic Roadmap"},
        {"type": "paragraph", "text": "Sovereign desktop automation roadmap for enterprise operations."},
        {"type": "paragraph", "text": "Secret operational budget numbers totaling $450,000."},
        {"type": "table", "text": "Milestone Delivery Schedule", "rows": [["M65", "Spatial"]]},
    ]
    doc_map = DocumentLayoutExtractor.extract_from_structured_content(
        document_id="doc-roadmap",
        title="Annual Roadmap",
        doc_format="pdf",
        content_sections=sections,
    )
    register_document_spatial_map(doc_map)
    yield
    guardian.resume()
    clear_document_cache()


def test_tool_registration_and_tiers():
    """Verify tool registration and RiskTier classification in ToolRegistry."""
    t0_layout = registry.get("get_document_spatial_layout")
    assert t0_layout is not None
    assert t0_layout.tier == 0

    t0_ground = registry.get("ground_document_element")
    assert t0_ground is not None
    assert t0_ground.tier == 0

    t1_annot = registry.get("annotate_visual_document")
    assert t1_annot is not None
    assert t1_annot.tier == 1

    t1_redact = registry.get("redact_document_region")
    assert t1_redact is not None
    assert t1_redact.tier == 1


def test_preview_generators():
    """Verify human preview generators produce clear, descriptive summaries."""
    p1 = _preview_get_document_spatial_layout({"document_id": "doc-test", "page_index": 2})
    assert "doc-test" in p1
    assert "page 2" in p1

    p2 = _preview_ground_document_element({"document_id": "doc-test", "query": "Financial Summary"})
    assert "Financial Summary" in p2

    p3 = _preview_annotate_document({"document_id": "doc-test", "page_index": 0, "annotation_type": "highlight", "content": "Review"})
    assert "highlight" in p3
    assert "Review" in p3

    p4 = _preview_redact_document({"document_id": "doc-test", "page_index": 1, "reason": "Secret Token"})
    assert "Secret Token" in p4


@pytest.mark.asyncio
async def test_tier0_get_document_spatial_layout():
    """Verify Tier 0 query retrieves pages, elements, and layout bounding boxes."""
    res = await get_document_spatial_layout(document_id="doc-roadmap", page_index=0)
    assert res["status"] == "success"
    assert res["document_id"] == "doc-roadmap"
    assert len(res["pages"]) == 1
    assert len(res["pages"][0]["elements"]) == 4


@pytest.mark.asyncio
async def test_tier0_ground_document_element():
    """Verify Tier 0 element grounding finds matching element bounding boxes."""
    res = await ground_document_element(document_id="doc-roadmap", query="Delivery Schedule")
    assert res["status"] == "success"
    assert res["match_count"] >= 1
    assert res["matches"][0]["element_type"] == "table"


@pytest.mark.asyncio
async def test_tier1_annotate_visual_document():
    """Verify Tier 1 visual annotation creates markup and audits to ActionLog."""
    res = await annotate_visual_document(
        document_id="doc-roadmap",
        page_index=0,
        annotation_type="sticky_note",
        bbox={"x": 0.1, "y": 0.1, "w": 0.3, "h": 0.1},
        content="Verified by Chief Architect",
    )
    assert res["status"] == "success"
    assert res["annotation"]["annotation_type"] == "sticky_note"

    # Verify ActionLog auditing
    recent = action_log.list_entries(limit=10)
    audited = [a for a in recent if a.get("tool") == "annotate_visual_document"]
    assert len(audited) > 0
    assert audited[0].get("decision") == "approved"

    # Verify Rule 8 anti-checkout barrier
    with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
        await annotate_visual_document(
            document_id="doc-roadmap",
            page_index=0,
            annotation_type="sticky_note",
            bbox={"x": 0.1, "y": 0.1, "w": 0.3, "h": 0.1},
            content="Please checkout on Stripe now.",
        )


@pytest.mark.asyncio
async def test_tier1_redact_document_region_wipes_metadata():
    """Verify Tier 1 redaction permanently wipes underlying text content."""
    # Locate the budget paragraph to redact
    ground_res = await ground_document_element(document_id="doc-roadmap", query="operational budget")
    assert ground_res["match_count"] == 1
    target_box = ground_res["matches"][0]["bbox"]

    redact_res = await redact_document_region(
        document_id="doc-roadmap",
        page_index=0,
        bbox=target_box,
        reason="Fiscal privacy",
    )
    assert redact_res["status"] == "success"
    assert redact_res["wiped_elements_count"] >= 1

    # Verify that querying layout now has [REDACTED]
    layout = await get_document_spatial_layout("doc-roadmap", page_index=0)
    elements = layout["pages"][0]["elements"]
    budget_elem = [e for e in elements if e["element_id"] == ground_res["matches"][0]["element_id"]][0]
    assert budget_elem["text_content"] == "[REDACTED]"
    assert budget_elem["metadata"].get("redacted") is True


@pytest.mark.asyncio
async def test_guardian_halt_blocks_tier1_tools():
    """Verify Guardian emergency stop blocks Tier 1 annotations and redactions."""
    guardian.resume()
    try:
        t_start = time.perf_counter()
        guardian.trigger()
        halt_latency = (time.perf_counter() - t_start) * 1000.0
        assert halt_latency < 25.0

        with pytest.raises(RuntimeError, match="Guardian emergency stop engaged"):
            await annotate_visual_document(
                document_id="doc-roadmap",
                page_index=0,
                annotation_type="highlight",
                bbox={"x": 0.1, "y": 0.1, "w": 0.3, "h": 0.1},
            )

        with pytest.raises(RuntimeError, match="Guardian emergency stop engaged"):
            await redact_document_region(
                document_id="doc-roadmap",
                page_index=0,
                bbox={"x": 0.1, "y": 0.1, "w": 0.3, "h": 0.1},
            )
    finally:
        guardian.resume()
