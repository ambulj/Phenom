"""
test_pointer_dwell_tracker.py
Unit tests for Milestone 65 Phase 65-03: Spatial Pointer & Dwell Gaze Context Tracker.
Verifies sub-20ms cursor coordinate resolution, reading dwell duration accumulation,
reading context synthesis, and Guardian halt interlocks.
"""

import pytest
import time
from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    DocumentElementType,
    DocumentSpatialMap,
)
from services.backend.spatial.document_layout_extractor import DocumentLayoutExtractor
from services.backend.spatial.pointer_dwell_tracker import PointerDwellTracker
from services.backend.safety.guardian import guardian


@pytest.fixture
def sample_spatial_map() -> DocumentSpatialMap:
    sections = [
        {"type": "heading", "text": "1. Introduction to Quantum Systems"},
        {"type": "paragraph", "text": "Quantum coherence requires isolated physical qubit registers."},
        {"type": "paragraph", "text": "Error mitigation protocols employ topological surface codes."},
        {"type": "table", "text": "Qubit Fidelity Table", "rows": [["Q0", "99.9%"]]},
    ]
    return DocumentLayoutExtractor.extract_from_structured_content(
        document_id="doc-quantum",
        title="Quantum Systems Spec",
        doc_format="pdf",
        content_sections=sections,
    )


def test_resolve_pointer_element_within_sla(sample_spatial_map):
    """Verify pointer coordinate resolution accurately detects element and satisfies < 20ms SLA."""
    tracker = PointerDwellTracker()
    heading_elem = sample_spatial_map.pages[0].elements[0]

    # Target point inside heading bbox center
    px = heading_elem.bbox.center_x
    py = heading_elem.bbox.center_y

    t0 = time.perf_counter()
    elem = tracker.resolve_pointer_element(sample_spatial_map, page_index=0, cursor_x=px, cursor_y=py)
    dt_ms = (time.perf_counter() - t0) * 1000.0

    assert elem is not None
    assert elem.element_id == heading_elem.element_id
    assert elem.element_type == DocumentElementType.HEADING
    assert dt_ms < 20.0, f"Resolution latency {dt_ms:.2f}ms exceeded 20ms SLA"

    # Target point in margin outside any element
    empty_elem = tracker.resolve_pointer_element(sample_spatial_map, page_index=0, cursor_x=0.01, cursor_y=0.01)
    assert empty_elem is None


def test_dwell_accumulation_and_reading_focus(sample_spatial_map):
    """Verify dwell time accumulates on same element and flags reading focus when >= 1.0s."""
    tracker = PointerDwellTracker()
    para_elem = sample_spatial_map.pages[0].elements[1]
    px = para_elem.bbox.center_x
    py = para_elem.bbox.center_y

    base_time = 1000.0

    # Step 1: Initial focus
    state1 = tracker.update_pointer_position(
        document_id="doc-quantum",
        page_index=0,
        cursor_x=px,
        cursor_y=py,
        spatial_map=sample_spatial_map,
        now=base_time,
    )
    assert state1.active_element_id == para_elem.element_id
    assert state1.dwell_duration_s == 0.0
    assert state1.is_reading_focus is False

    # Step 2: Dwell after 0.5s (still accumulating)
    state2 = tracker.update_pointer_position(
        document_id="doc-quantum",
        page_index=0,
        cursor_x=px,
        cursor_y=py,
        spatial_map=sample_spatial_map,
        now=base_time + 0.5,
    )
    assert state2.active_element_id == para_elem.element_id
    assert state2.dwell_duration_s == 0.5
    assert state2.is_reading_focus is False

    # Step 3: Dwell after 1.2s total (passes 1.0s threshold -> reading focus active)
    state3 = tracker.update_pointer_position(
        document_id="doc-quantum",
        page_index=0,
        cursor_x=px,
        cursor_y=py,
        spatial_map=sample_spatial_map,
        now=base_time + 1.2,
    )
    assert state3.dwell_duration_s == 1.2
    assert state3.is_reading_focus is True

    # Step 4: Move pointer to table element -> dwell resets to 0.0
    table_elem = sample_spatial_map.pages[0].elements[3]
    state4 = tracker.update_pointer_position(
        document_id="doc-quantum",
        page_index=0,
        cursor_x=table_elem.bbox.center_x,
        cursor_y=table_elem.bbox.center_y,
        spatial_map=sample_spatial_map,
        now=base_time + 1.4,
    )
    assert state4.active_element_id == table_elem.element_id
    assert state4.dwell_duration_s == 0.0
    assert state4.is_reading_focus is False


def test_active_reading_context_synthesis(sample_spatial_map):
    """Verify synthesized reading context includes section heading and surrounding snippets."""
    tracker = PointerDwellTracker()
    para_elem = sample_spatial_map.pages[0].elements[1]

    # Dwell on paragraph for 1.5 seconds
    tracker.update_pointer_position("doc-quantum", 0, para_elem.bbox.center_x, para_elem.bbox.center_y, sample_spatial_map, now=100.0)
    tracker.update_pointer_position("doc-quantum", 0, para_elem.bbox.center_x, para_elem.bbox.center_y, sample_spatial_map, now=101.5)

    context = tracker.get_active_reading_context("doc-quantum", sample_spatial_map)
    assert context["has_focus"] is True
    assert "Introduction to Quantum Systems" in context["section_heading"]
    assert context["reading_element"]["element_id"] == para_elem.element_id
    assert "topological surface codes" in context["next_element_snippet"]


def test_clear_dwell_cache_ephemeral_hygiene(sample_spatial_map):
    """Verify clearing dwell cache on window change purges ephemeral tracking states."""
    tracker = PointerDwellTracker()
    para_elem = sample_spatial_map.pages[0].elements[1]

    tracker.update_pointer_position("doc-temp", 0, para_elem.bbox.center_x, para_elem.bbox.center_y, sample_spatial_map)
    assert "doc-temp" in tracker._dwell_states

    tracker.clear_dwell_cache("doc-temp")
    assert "doc-temp" not in tracker._dwell_states


def test_guardian_halt_blocks_pointer_resolution(sample_spatial_map):
    """Verify Guardian halt immediately blocks pointer resolution (< 25ms SLA)."""
    guardian.resume()
    tracker = PointerDwellTracker()

    try:
        t_start = time.perf_counter()
        guardian.trigger()
        halt_latency = (time.perf_counter() - t_start) * 1000.0
        assert halt_latency < 25.0

        with pytest.raises(RuntimeError, match="Guardian emergency stop engaged"):
            tracker.resolve_pointer_element(sample_spatial_map, 0, 0.5, 0.5)
    finally:
        guardian.resume()


def test_pointer_resolution_out_of_bounds_page(sample_spatial_map):
    """Verify resolving pointer on invalid/out-of-bounds page index gracefully returns None."""
    tracker = PointerDwellTracker()
    res = tracker.resolve_pointer_element(sample_spatial_map, page_index=99, cursor_x=0.5, cursor_y=0.5)
    assert res is None

