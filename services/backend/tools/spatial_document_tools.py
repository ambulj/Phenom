"""
spatial_document_tools.py
Safety Engine ToolDefinitions for Multi-Modal Spatial Document Workspace (Milestone 65).
Registers:
- get_document_spatial_layout (Tier 0): Query geometric layout bounding boxes
- ground_document_element (Tier 0): Locate keywords, headings, or tables on a document
- annotate_visual_document (Tier 1): Apply highlights, sticky notes, or stamps with preview
- redact_document_region (Tier 1): Permanently blackout sensitive regions with preview
"""

from __future__ import annotations

import time
import logging
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    AnnotationType,
    DocumentElementType,
    DocumentSpatialMap,
)
from services.backend.spatial.document_layout_extractor import (
    DocumentLayoutExtractor,
    enforce_anti_checkout,
    Rule8ViolationError,
)
from services.backend.spatial.document_annotation_engine import DocumentAnnotationEngine
from services.backend.spatial.pointer_dwell_tracker import PointerDwellTracker

logger = logging.getLogger(__name__)

# Shared workspace state singletons
_annotation_engine = DocumentAnnotationEngine()
_dwell_tracker = PointerDwellTracker()
_document_cache: Dict[str, DocumentSpatialMap] = {}


def register_document_spatial_map(doc_map: DocumentSpatialMap) -> None:
    """Caches a document spatial map in volatile RAM."""
    _document_cache[doc_map.document_id] = doc_map


def get_shared_annotation_engine() -> DocumentAnnotationEngine:
    return _annotation_engine


def get_shared_dwell_tracker() -> PointerDwellTracker:
    return _dwell_tracker


def clear_document_cache() -> None:
    _document_cache.clear()
    _dwell_tracker.clear_dwell_cache()


# ---------------- 1. GET DOCUMENT SPATIAL LAYOUT (Tier 0) ----------------

class GetDocumentSpatialLayoutArgs(BaseModel):
    document_id: str = Field(description="Target document unique identifier")
    page_index: Optional[int] = Field(default=None, description="Optional zero-indexed page number")


def _preview_get_document_spatial_layout(args: Dict[str, Any]) -> str:
    doc_id = args.get("document_id", "unknown")
    page = args.get("page_index")
    page_str = f" page {page}" if page is not None else ""
    return f"Query spatial layout for document '{doc_id}'{page_str}"


@registry.register(
    name="get_document_spatial_layout",
    tier=0,
    description="Retrieves normalized geometric layout bounding boxes and document elements in volatile RAM.",
    args_schema=GetDocumentSpatialLayoutArgs,
    preview_fn=_preview_get_document_spatial_layout,
)
async def get_document_spatial_layout(
    document_id: str,
    page_index: Optional[int] = None,
) -> Dict[str, Any]:
    """Tier 0 read-only spatial layout query."""
    t_start = time.perf_counter()

    if guardian.is_halted:
        return {"status": "halted", "error": "GUARDIAN_HALTED", "pages": []}

    enforce_anti_checkout(document_id)

    doc_map = _document_cache.get(document_id)
    if not doc_map:
        return {"status": "not_found", "error": f"Document '{document_id}' not loaded in spatial workspace"}

    if page_index is not None:
        if page_index < len(doc_map.pages):
            pages_data = [doc_map.pages[page_index].model_dump()]
        else:
            pages_data = []
    else:
        pages_data = [p.model_dump() for p in doc_map.pages]

    annots = _annotation_engine.list_annotations(document_id, page_index=page_index)
    duration_ms = (time.perf_counter() - t_start) * 1000.0

    return {
        "status": "success",
        "document_id": document_id,
        "title": doc_map.title,
        "format": doc_map.format,
        "pages": pages_data,
        "annotations": [a.model_dump() for a in annots],
        "duration_ms": round(duration_ms, 2),
    }


# ---------------- 2. GROUND DOCUMENT ELEMENT (Tier 0) ----------------

class GroundDocumentElementArgs(BaseModel):
    document_id: str = Field(description="Target document unique identifier")
    query: str = Field(description="Text substring or heading title to locate")
    element_type: Optional[str] = Field(default=None, description="Optional element type filter (heading, paragraph, table, figure, signature_block)")


def _preview_ground_document_element(args: Dict[str, Any]) -> str:
    doc_id = args.get("document_id", "unknown")
    q = args.get("query", "")
    return f"Locate spatial coordinates for '{q}' in document '{doc_id}'"


@registry.register(
    name="ground_document_element",
    tier=0,
    description="Locates specific keywords, sections, headings, or tables on a document and returns normalized spatial bounding boxes.",
    args_schema=GroundDocumentElementArgs,
    preview_fn=_preview_ground_document_element,
)
async def ground_document_element(
    document_id: str,
    query: str,
    element_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Tier 0 read-only spatial grounding."""
    t_start = time.perf_counter()

    if guardian.is_halted:
        return {"status": "halted", "error": "GUARDIAN_HALTED", "matches": []}

    enforce_anti_checkout(query)

    doc_map = _document_cache.get(document_id)
    if not doc_map:
        return {"status": "not_found", "error": f"Document '{document_id}' not loaded in spatial workspace"}

    elem_type_enum = None
    if element_type:
        try:
            elem_type_enum = DocumentElementType(element_type.lower())
        except Exception:
            pass

    matches = DocumentLayoutExtractor.find_elements_by_query(doc_map, query=query, element_type=elem_type_enum)
    duration_ms = (time.perf_counter() - t_start) * 1000.0

    return {
        "status": "success",
        "document_id": document_id,
        "query": query,
        "match_count": len(matches),
        "matches": [m.model_dump() for m in matches],
        "duration_ms": round(duration_ms, 2),
    }


# ---------------- 3. ANNOTATE VISUAL DOCUMENT (Tier 1) ----------------

class AnnotateVisualDocumentArgs(BaseModel):
    document_id: str = Field(description="Target document unique identifier")
    page_index: int = Field(ge=0, description="Target page number (zero-indexed)")
    annotation_type: str = Field(description="Annotation type: 'highlight', 'sticky_note', 'stamp'")
    bbox: Dict[str, float] = Field(description="Normalized coordinates: {'x': float, 'y': float, 'w': float, 'h': float}")
    content: Optional[str] = Field(default=None, description="Optional note text or stamp badge label")
    color: Optional[str] = Field(default=None, description="Optional hex color code")


def _preview_annotate_document(args: Dict[str, Any]) -> str:
    doc_id = args.get("document_id", "unknown")
    page = args.get("page_index", 0)
    atype = args.get("annotation_type", "markup")
    content = args.get("content")
    content_str = f" ('{content}')" if content else ""
    return f"Add visual {atype}{content_str} to document '{doc_id}' page {page}"


@registry.register(
    name="annotate_visual_document",
    tier=1,
    description="Adds visual markup annotations (highlights, sticky notes, approval stamps) to a document page with human preview.",
    args_schema=AnnotateVisualDocumentArgs,
    preview_fn=_preview_annotate_document,
)
async def annotate_visual_document(
    document_id: str,
    page_index: int,
    annotation_type: str,
    bbox: Dict[str, float],
    content: Optional[str] = None,
    color: Optional[str] = None,
) -> Dict[str, Any]:
    """Tier 1 visual document annotation under Guardian supervision."""
    t_start = time.perf_counter()

    if guardian.is_halted:
        action_log.log_action(
            tool="annotate_visual_document",
            tier=1,
            args={"document_id": document_id, "error": "Guardian kill switch is active"},
            decision="denied",
            result_status="FAILED",
            source="tool",
        )
        raise RuntimeError("Cannot annotate document: Guardian emergency stop engaged.")

    if content:
        enforce_anti_checkout(content)

    atype_enum = AnnotationType(annotation_type.lower())
    box_obj = BoundingBox2D(
        x=float(bbox.get("x", 0.0)),
        y=float(bbox.get("y", 0.0)),
        w=float(bbox.get("w", 0.1)),
        h=float(bbox.get("h", 0.1)),
    )

    annot = _annotation_engine.add_annotation(
        document_id=document_id,
        page_index=page_index,
        annotation_type=atype_enum,
        bbox=box_obj,
        content=content,
        color=color,
    )

    duration_ms = (time.perf_counter() - t_start) * 1000.0

    action_log.log_action(
        tool="annotate_visual_document",
        tier=1,
        args={
            "document_id": document_id,
            "page_index": page_index,
            "annotation_type": annotation_type,
            "duration_ms": round(duration_ms, 2),
        },
        decision="approved",
        result_status="SUCCESS",
        source="tool",
    )

    return {
        "status": "success",
        "annotation": annot.model_dump(),
        "duration_ms": round(duration_ms, 2),
    }


# ---------------- 4. REDACT DOCUMENT REGION (Tier 1) ----------------

class RedactDocumentRegionArgs(BaseModel):
    document_id: str = Field(description="Target document unique identifier")
    page_index: int = Field(ge=0, description="Target page number (zero-indexed)")
    bbox: Dict[str, float] = Field(description="Normalized coordinates: {'x': float, 'y': float, 'w': float, 'h': float}")
    reason: Optional[str] = Field(default="Confidential", description="Reason for redaction")


def _preview_redact_document(args: Dict[str, Any]) -> str:
    doc_id = args.get("document_id", "unknown")
    page = args.get("page_index", 0)
    reason = args.get("reason", "Confidential")
    return f"Permanently blackout sensitive region on document '{doc_id}' page {page} (reason: {reason})"


@registry.register(
    name="redact_document_region",
    tier=1,
    description="Permanently blacks out a document bounding box and wipes underlying text metadata from volatile memory.",
    args_schema=RedactDocumentRegionArgs,
    preview_fn=_preview_redact_document,
)
async def redact_document_region(
    document_id: str,
    page_index: int,
    bbox: Dict[str, float],
    reason: Optional[str] = "Confidential",
) -> Dict[str, Any]:
    """Tier 1 permanent redaction under Guardian supervision."""
    t_start = time.perf_counter()

    if guardian.is_halted:
        action_log.log_action(
            tool="redact_document_region",
            tier=1,
            args={"document_id": document_id, "error": "Guardian kill switch is active"},
            decision="denied",
            result_status="FAILED",
            source="tool",
        )
        raise RuntimeError("Cannot redact document: Guardian emergency stop engaged.")

    doc_map = _document_cache.get(document_id)
    box_obj = BoundingBox2D(
        x=float(bbox.get("x", 0.0)),
        y=float(bbox.get("y", 0.0)),
        w=float(bbox.get("w", 0.1)),
        h=float(bbox.get("h", 0.1)),
    )

    if doc_map:
        annot, wiped_count = _annotation_engine.apply_redaction_to_spatial_map(
            spatial_map=doc_map,
            page_index=page_index,
            target_bbox=box_obj,
            reason=reason or "Confidential",
        )
    else:
        annot = _annotation_engine.add_annotation(
            document_id=document_id,
            page_index=page_index,
            annotation_type=AnnotationType.REDACTION,
            bbox=box_obj,
            content=f"[REDACTED: {reason}]",
            color="#000000",
        )
        wiped_count = 0

    duration_ms = (time.perf_counter() - t_start) * 1000.0

    action_log.log_action(
        tool="redact_document_region",
        tier=1,
        args={
            "document_id": document_id,
            "page_index": page_index,
            "wiped_elements_count": wiped_count,
            "duration_ms": round(duration_ms, 2),
        },
        decision="approved",
        result_status="SUCCESS",
        source="tool",
    )

    return {
        "status": "success",
        "redaction": annot.model_dump(),
        "wiped_elements_count": wiped_count,
        "duration_ms": round(duration_ms, 2),
    }
