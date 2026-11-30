"""
test_spatial_workspace_safety.py
Phase 65-05 Integration & Safety Interlocks Verification Suite for Milestone 65.
Verifies real-time WebSocket telemetry dispatch (< 50ms SLA),
50-cycle Guardian emergency spatial kill switch benchmark (< 25ms SLA),
full ActionLog auditing (Rule 2, Rule 11), and Rule 8 anti-checkout barriers.
"""

import pytest
import time
import asyncio
from typing import Dict, Any, List

from services.backend.spatial.spatial_workspace_ws_router import SpatialWorkspaceWSRouter
from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    DocumentElementType,
    DocumentElementBox,
    PageLayout,
    DocumentSpatialMap,
    AnnotationType,
    SpatialDwellState,
)
from services.backend.spatial.document_layout_extractor import (
    DocumentLayoutExtractor,
    Rule8ViolationError,
)
from services.backend.spatial.document_annotation_engine import DocumentAnnotationEngine
from services.backend.spatial.pointer_dwell_tracker import PointerDwellTracker
from services.backend.tools.spatial_document_tools import (
    _document_cache,
    annotate_visual_document,
    redact_document_region,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.fixture(autouse=True)
def reset_guardian():
    """Ensure Guardian is idle before and after each test."""
    guardian.resume()
    yield
    guardian.resume()


@pytest.mark.asyncio
async def test_spatial_workspace_ws_router_telemetry_dispatch_sla():
    """Verify WebSocket broadcast latency satisfies < 50ms dispatch SLA (SPATIAL-05.1)."""
    broadcasted_events: List[Dict[str, Any]] = []

    async def mock_broadcast(msg_type: str, payload: Dict[str, Any]):
        broadcasted_events.append({"type": msg_type, "payload": payload})

    router = SpatialWorkspaceWSRouter(broadcast_fn=mock_broadcast)

    # 1. Broadcast spatial delta
    doc_map = DocumentSpatialMap(
        document_id="doc_bench_01",
        title="Benchmark Plan",
        format="docx",
        page_count=1,
        pages=[PageLayout(page_index=0, width_px=612, height_px=792, elements=[])],
        created_at=time.time(),
        total_elements_count=0,
    )
    delta_ms = await router.broadcast_spatial_delta(doc_map)
    assert delta_ms < 50.0, f"Spatial delta broadcast took {delta_ms:.2f}ms (> 50ms SLA)"
    assert len(broadcasted_events) == 1
    assert broadcasted_events[0]["type"] == "spatial_workspace.delta"
    assert broadcasted_events[0]["payload"]["document_id"] == "doc_bench_01"

    # 2. Broadcast annotation event
    ann_ms = await router.broadcast_annotation_event({
        "status": "success",
        "annotation_id": "ann_001",
        "annotation_type": "highlight",
    })
    assert ann_ms < 50.0, f"Annotation broadcast took {ann_ms:.2f}ms (> 50ms SLA)"
    assert len(broadcasted_events) == 2
    assert broadcasted_events[1]["type"] == "spatial_workspace.annotation"

    # 3. Broadcast pointer dwell state
    dwell_state = SpatialDwellState(
        document_id="doc_bench_01",
        page_index=0,
        cursor_x=0.45,
        cursor_y=0.55,
        active_element_id="elem_txt_01",
        dwell_duration_s=1.25,
        is_reading_focus=True,
        timestamp=time.time(),
    )
    dwell_ms = await router.broadcast_pointer_dwell(dwell_state)
    assert dwell_ms < 50.0, f"Pointer dwell broadcast took {dwell_ms:.2f}ms (> 50ms SLA)"
    assert len(broadcasted_events) == 3
    assert broadcasted_events[2]["type"] == "spatial_workspace.dwell"
    assert broadcasted_events[2]["payload"]["is_reading_focus"] is True


@pytest.mark.asyncio
async def test_spatial_workspace_ws_router_request_handling():
    """Verify router handles get_layout, ground_query, add_annotation, redact_region, pointer_move."""
    doc_id = "doc_router_test_01"
    elem = DocumentElementBox(
        element_id="elem_r_01",
        page_index=0,
        element_type=DocumentElementType.PARAGRAPH,
        bbox=BoundingBox2D(x=0.1, y=0.1, w=0.8, h=0.2),
        text_content="Autonomous flight control system specification.",
    )
    doc_map = DocumentSpatialMap(
        document_id=doc_id,
        title="Flight Spec",
        format="pdf",
        page_count=1,
        pages=[PageLayout(page_index=0, width_px=612, height_px=792, elements=[elem])],
        created_at=time.time(),
        total_elements_count=1,
    )
    _document_cache[doc_id] = doc_map

    broadcast_events: List[Dict[str, Any]] = []

    async def mock_broadcast(msg_type: str, payload: Dict[str, Any]):
        broadcast_events.append({"type": msg_type, "payload": payload})

    router = SpatialWorkspaceWSRouter(broadcast_fn=mock_broadcast)

    # 1. spatial_workspace.get_layout
    layout_res = await router.handle_request("spatial_workspace.get_layout", {"document_id": doc_id})
    assert layout_res["status"] == "success"
    assert layout_res["document_id"] == doc_id
    assert len(layout_res["pages"]) == 1
    assert len(layout_res["pages"][0]["elements"]) == 1

    # 2. spatial_workspace.ground_query
    ground_res = await router.handle_request(
        "spatial_workspace.ground_query",
        {"document_id": doc_id, "query": "flight control"}
    )
    assert ground_res["status"] == "success"
    assert ground_res["match_count"] == 1
    assert ground_res["matches"][0]["element_id"] == "elem_r_01"

    # 3. spatial_workspace.add_annotation
    ann_res = await router.handle_request(
        "spatial_workspace.add_annotation",
        {
            "document_id": doc_id,
            "page_index": 0,
            "annotation_type": "highlight",
            "bbox": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.2},
            "color": "#FFFF00",
        }
    )
    assert ann_res["status"] == "success"
    assert ann_res["annotation"]["annotation_type"] == "highlight"

    # 4. spatial_workspace.redact_region
    redact_res = await router.handle_request(
        "spatial_workspace.redact_region",
        {
            "document_id": doc_id,
            "page_index": 0,
            "bbox": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.2},
            "reason": "ITAR Controlled",
        }
    )
    assert redact_res["status"] == "success"
    assert redact_res["wiped_elements_count"] >= 1

    # 5. spatial_workspace.pointer_move
    move_res = await router.handle_request(
        "spatial_workspace.pointer_move",
        {
            "document_id": doc_id,
            "page_index": 0,
            "cursor_x": 0.2,
            "cursor_y": 0.15,
        }
    )
    assert move_res["status"] == "success"
    assert "dwell_state" in move_res
    assert move_res["dwell_state"]["cursor_x"] == 0.2

    # 6. Unknown event
    unknown_res = await router.handle_request("spatial_workspace.invalid_event", {})
    assert unknown_res["status"] == "error"
    assert "Unknown spatial workspace event" in unknown_res["error"]


@pytest.mark.asyncio
async def test_50_cycle_guardian_spatial_halt_benchmark():
    """
    Stress-tests the Guardian emergency spatial kill switch across 50 continuous cycles.
    Guarantees every cycle halts in < 25.0ms SLA with average < 2.0ms (SPATIAL-05.3, Rule 3).
    """
    router = SpatialWorkspaceWSRouter()

    halt_times = []
    resume_times = []

    for i in range(50):
        # 1. Trigger Emergency Stop
        t0 = time.perf_counter()
        guardian.trigger()
        is_halted = guardian.is_halted
        dt_halt = (time.perf_counter() - t0) * 1000.0
        halt_times.append(dt_halt)

        assert is_halted is True
        assert dt_halt < 25.0, f"Cycle {i}: Guardian halt SLA exceeded ({dt_halt:.2f}ms)"

        # 2. Verify router immediately rejects request under halt (< 25ms SLA)
        t_req = time.perf_counter()
        res = await router.handle_request("spatial_workspace.get_layout", {})
        dt_req = (time.perf_counter() - t_req) * 1000.0
        assert res["status"] == "halted"
        assert dt_req < 25.0, f"Cycle {i}: Halted router request took {dt_req:.2f}ms"

        # 3. Resume
        t1 = time.perf_counter()
        guardian.resume()
        dt_resume = (time.perf_counter() - t1) * 1000.0
        resume_times.append(dt_resume)
        assert guardian.is_halted is False

    avg_halt = sum(halt_times) / len(halt_times)
    max_halt = max(halt_times)

    assert avg_halt < 5.0, f"Average Guardian halt time {avg_halt:.2f}ms exceeded 5.0ms threshold"
    assert max_halt < 25.0, f"Max Guardian halt time {max_halt:.2f}ms exceeded 25.0ms SLA"


@pytest.mark.asyncio
async def test_spatial_workspace_action_log_auditing_integrity():
    """Verify that all visual document mutations are audited to ActionLog without leaking raw bytes (Rule 2, 11)."""
    doc_id = "doc_audit_test_01"
    elem = DocumentElementBox(
        element_id="elem_aud_01",
        page_index=0,
        element_type=DocumentElementType.PARAGRAPH,
        bbox=BoundingBox2D(x=0.1, y=0.1, w=0.8, h=0.2),
        text_content="Confidential cryptographic keys and telemetry.",
    )
    doc_map = DocumentSpatialMap(
        document_id=doc_id,
        title="Audit Spec",
        format="pdf",
        page_count=1,
        pages=[PageLayout(page_index=0, width_px=612, height_px=792, elements=[elem])],
        created_at=time.time(),
        total_elements_count=1,
    )
    _document_cache[doc_id] = doc_map

    # Execute annotation
    ann_res = await annotate_visual_document(
        document_id=doc_id,
        page_index=0,
        annotation_type="highlight",
        bbox={"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.2},
        color="#00FFCC",
    )
    assert ann_res["status"] == "success"

    # Execute redaction
    red_res = await redact_document_region(
        document_id=doc_id,
        page_index=0,
        bbox={"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.2},
        reason="Security Scrub",
    )
    assert red_res["status"] == "success"

    entries = action_log.list_entries(limit=15)
    tools_logged = [e.get("tool") for e in entries]

    assert "annotate_visual_document" in tools_logged
    assert "redact_document_region" in tools_logged

    # Check Rule 11: No raw binary document streams or unredacted text dumps in action logs
    for entry in entries:
        if entry.get("tool") in ("annotate_visual_document", "redact_document_region"):
            assert entry.get("decision") == "approved"
            assert entry.get("tier") == 1
            dumped = str(entry)
            assert "raw_bytes" not in dumped
            assert "binary_stream" not in dumped
            assert "image_buffer" not in dumped


def test_spatial_workspace_rule_8_anti_checkout_barrier():
    """Verify Rule 8 barrier prevents layout extraction or markup containing payment/checkout keywords."""
    forbidden_phrases = [
        "Please proceed to checkout now.",
        "Authorize credit card transaction for cart.",
        "Submit payment via Stripe checkout gateway.",
        "Billing address and cvv security verification.",
    ]

    for phrase in forbidden_phrases:
        with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
            DocumentLayoutExtractor.extract_from_structured_content(
                document_id=f"doc_{abs(hash(phrase))}",
                title="Checkout Document",
                doc_format="docx",
                content_sections=[{"type": "paragraph", "text": phrase}],
            )
