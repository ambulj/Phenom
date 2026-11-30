"""
test_document_annotation_engine.py
Unit tests for Milestone 65 Phase 65-02: Visual Document Annotation & Stamp Engine.
Verifies highlights, notes, stamps, permanent metadata-wiping redactions, atomic backups,
Rule 8 anti-checkout enforcement, and Guardian emergency halt.
"""

import pytest
import time
from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    AnnotationType,
    AnnotationItem,
    DocumentElementType,
    DocumentSpatialMap,
)
from services.backend.spatial.document_layout_extractor import (
    DocumentLayoutExtractor,
    Rule8ViolationError,
)
from services.backend.spatial.document_annotation_engine import DocumentAnnotationEngine
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


def test_add_annotations_highlights_notes_stamps():
    """Verify adding highlights, sticky notes, and approval stamps."""
    engine = DocumentAnnotationEngine()
    bbox = BoundingBox2D(x=0.1, y=0.1, w=0.8, h=0.1)

    # 1. Highlight
    h_item = engine.add_annotation(
        document_id="doc-annot-1",
        page_index=0,
        annotation_type=AnnotationType.HIGHLIGHT,
        bbox=bbox,
    )
    assert h_item.annotation_type == AnnotationType.HIGHLIGHT
    assert h_item.color == "#fef08a"

    # 2. Sticky Note
    note_item = engine.add_annotation(
        document_id="doc-annot-1",
        page_index=0,
        annotation_type=AnnotationType.STICKY_NOTE,
        bbox=bbox,
        content="Review paragraph 2 carefully.",
    )
    assert note_item.annotation_type == AnnotationType.STICKY_NOTE
    assert "Review paragraph" in note_item.content

    # 3. Approval Stamp
    stamp_item = engine.add_annotation(
        document_id="doc-annot-1",
        page_index=0,
        annotation_type=AnnotationType.STAMP,
        bbox=bbox,
        content="APPROVED - SENTINEL LEVEL 1",
    )
    assert stamp_item.annotation_type == AnnotationType.STAMP
    assert stamp_item.color == "#22c55e"

    # Verify listing
    all_annots = engine.list_annotations("doc-annot-1")
    assert len(all_annots) == 3


def test_permanent_blackout_redaction_wipes_underlying_metadata():
    """Verify redaction permanently masks text metadata of overlapping elements (SPATIAL-02.3)."""
    engine = DocumentAnnotationEngine()
    sections = [
        {"type": "heading", "text": "Project Overview"},
        {"type": "paragraph", "text": "Classified confidential security token inside this paragraph."},
    ]
    spatial_map = DocumentLayoutExtractor.extract_from_structured_content(
        document_id="doc-classified",
        title="Classified Brief",
        doc_format="pdf",
        content_sections=sections,
    )

    # Paragraph element is the second item on page 0
    para_elem = spatial_map.pages[0].elements[1]
    assert "confidential security token" in para_elem.text_content

    # Apply redaction directly over paragraph bbox
    redaction_annot, count = engine.apply_redaction_to_spatial_map(
        spatial_map=spatial_map,
        page_index=0,
        target_bbox=para_elem.bbox,
        reason="Security isolation",
    )

    assert count == 1
    assert redaction_annot.annotation_type == AnnotationType.REDACTION
    assert redaction_annot.is_redacted is True
    # Crucial security guarantee: underlying text wiped from memory
    assert para_elem.text_content == "[REDACTED]"
    assert para_elem.metadata.get("redacted") is True


def test_atomic_backup_preserves_original(tmp_path):
    """Verify non-destructive atomic backup creation prior to modifications (Rule 7, SPATIAL-02.2)."""
    engine = DocumentAnnotationEngine()
    orig_file = tmp_path / "original_contract.docx"
    orig_file.write_text("Original contract contents here.", encoding="utf-8")

    bak_path = engine.create_atomic_backup(str(orig_file))
    assert bak_path is not None
    assert bak_path.endswith(".bak")

    # Verify backup exists and content matches
    with open(bak_path, "r", encoding="utf-8") as f:
        assert f.read() == "Original contract contents here."


def test_rule_8_anti_checkout_barrier_in_annotations():
    """Verify Rule 8 barrier prevents adding annotations containing payment/checkout directives."""
    engine = DocumentAnnotationEngine()
    bbox = BoundingBox2D(x=0.1, y=0.1, w=0.5, h=0.1)

    forbidden_notes = [
        "Please checkout this order on Stripe.",
        "Authorize credit card payment now.",
        "Submit PayPal billing details.",
    ]
    for text in forbidden_notes:
        with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
            engine.add_annotation(
                document_id="doc-checkout",
                page_index=0,
                annotation_type=AnnotationType.STICKY_NOTE,
                bbox=bbox,
                content=text,
            )


def test_guardian_emergency_stop_halts_annotation():
    """Verify Guardian emergency halt blocks annotation additions and logs denial."""
    guardian.resume()
    engine = DocumentAnnotationEngine()
    bbox = BoundingBox2D(x=0.1, y=0.1, w=0.5, h=0.1)

    try:
        t_start = time.perf_counter()
        guardian.trigger()
        halt_latency = (time.perf_counter() - t_start) * 1000.0
        assert halt_latency < 25.0

        with pytest.raises(RuntimeError, match="Guardian emergency stop engaged"):
            engine.add_annotation(
                document_id="doc-halted",
                page_index=0,
                annotation_type=AnnotationType.HIGHLIGHT,
                bbox=bbox,
            )

        # Verify action log recorded denial
        recent = action_log.list_entries(limit=10)
        denials = [a for a in recent if a.get("tool") == "document_annotation_engine"]
        assert len(denials) > 0
        assert denials[0].get("decision") == "denied"
    finally:
        guardian.resume()


def test_clear_and_filter_annotations():
    """Verify filtering annotations by page index and clearing by document id."""
    engine = DocumentAnnotationEngine()
    bbox = BoundingBox2D(x=0.1, y=0.1, w=0.5, h=0.1)

    engine.add_annotation("doc-multi", 0, AnnotationType.HIGHLIGHT, bbox)
    engine.add_annotation("doc-multi", 1, AnnotationType.STICKY_NOTE, bbox, content="Page 2 note")
    engine.add_annotation("doc-multi", 1, AnnotationType.HIGHLIGHT, bbox)

    # Filter page 1
    p1_items = engine.list_annotations("doc-multi", page_index=1)
    assert len(p1_items) == 2

    # Filter by type
    p1_notes = engine.list_annotations("doc-multi", page_index=1, annotation_type=AnnotationType.STICKY_NOTE)
    assert len(p1_notes) == 1

    # Clear
    cleared = engine.clear_annotations("doc-multi")
    assert cleared == 3
    assert len(engine.list_annotations("doc-multi")) == 0
