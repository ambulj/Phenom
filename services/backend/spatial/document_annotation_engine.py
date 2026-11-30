"""
document_annotation_engine.py
Visual Document Annotation, Stamp, and Redaction Sentinel Engine (Milestone 65).
Applies highlights, sticky notes, approval stamps, and permanent blackout redactions in volatile RAM.
Enforces non-destructive atomic backups (.bak), Guardian emergency stops, and Rule 8 anti-checkout barriers.
"""

from __future__ import annotations

import os
import shutil
import time
import uuid
import logging
from typing import Dict, Any, List, Optional, Tuple

from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    AnnotationType,
    AnnotationItem,
    DocumentElementBox,
    DocumentSpatialMap,
)
from services.backend.spatial.document_layout_extractor import enforce_anti_checkout
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)


class DocumentAnnotationEngine:
    """Manages visual annotations, approval stamps, and redactions across documents."""

    def __init__(self):
        # In-RAM registry of annotations keyed by document_id
        self._annotations: Dict[str, List[AnnotationItem]] = {}

    def add_annotation(
        self,
        document_id: str,
        page_index: int,
        annotation_type: AnnotationType,
        bbox: BoundingBox2D,
        content: Optional[str] = None,
        color: Optional[str] = None,
        created_by: str = "phenom_sentinel",
    ) -> AnnotationItem:
        """
        Adds a visual markup annotation to a document page in volatile RAM.
        Enforces Rule 8 anti-checkout checks and Guardian halt state.
        """
        t_start = time.perf_counter()

        # 1. Guardian Emergency Stop Check (< 25ms SLA)
        if guardian.is_halted:
            action_log.log_action(
                tool="document_annotation_engine",
                tier=1,
                args={"document_id": document_id, "action": "add_annotation", "error": "Guardian kill switch is active"},
                decision="denied",
                result_status="FAILED",
                source="spatial_workspace",
            )
            raise RuntimeError("Document annotation aborted: Guardian emergency stop engaged.")

        # 2. Rule 8 Anti-Checkout Barrier
        if content:
            enforce_anti_checkout(content)

        # Default color palettes
        if not color:
            if annotation_type == AnnotationType.HIGHLIGHT:
                color = "#fef08a"  # Soft yellow
            elif annotation_type == AnnotationType.STICKY_NOTE:
                color = "#38bdf8"  # Cyan note
            elif annotation_type == AnnotationType.STAMP:
                color = "#22c55e" if (content and "APPROVED" in content.upper()) else "#ef4444"
            elif annotation_type == AnnotationType.REDACTION:
                color = "#000000"  # Solid black
            else:
                color = "#a855f7"

        item = AnnotationItem(
            annotation_id=f"annot-{uuid.uuid4().hex[:8]}",
            document_id=document_id,
            page_index=page_index,
            annotation_type=annotation_type,
            bbox=bbox,
            color=color,
            content=content,
            created_by=created_by,
            created_at=time.time(),
            is_redacted=(annotation_type == AnnotationType.REDACTION),
        )

        if document_id not in self._annotations:
            self._annotations[document_id] = []
        self._annotations[document_id].append(item)

        latency_ms = (time.perf_counter() - t_start) * 1000.0

        # ActionLog Auditing (Rule 2 & Rule 11)
        action_log.log_action(
            tool="document_annotation_engine",
            tier=1,
            args={
                "document_id": document_id,
                "annotation_type": annotation_type.value,
                "page_index": page_index,
                "has_content": bool(content),
                "latency_ms": round(latency_ms, 2),
            },
            decision="approved",
            result_status="SUCCESS",
            source="spatial_workspace",
        )

        return item

    def apply_redaction_to_spatial_map(
        self,
        spatial_map: DocumentSpatialMap,
        page_index: int,
        target_bbox: BoundingBox2D,
        reason: str = "Confidential redaction",
    ) -> Tuple[AnnotationItem, int]:
        """
        Applies a permanent blackout redaction mask and wipes underlying text metadata
        from overlapping document elements in the spatial map (SPATIAL-02.3).
        """
        # Add the blackout annotation
        redaction_annot = self.add_annotation(
            document_id=spatial_map.document_id,
            page_index=page_index,
            annotation_type=AnnotationType.REDACTION,
            bbox=target_bbox,
            content=f"[REDACTED: {reason}]",
            color="#000000",
        )

        redacted_elements_count = 0
        if page_index < len(spatial_map.pages):
            page = spatial_map.pages[page_index]
            for elem in page.elements:
                # Check for overlap between element bounding box and target redaction bbox
                overlap_x = max(0.0, min(elem.bbox.x + elem.bbox.w, target_bbox.x + target_bbox.w) - max(elem.bbox.x, target_bbox.x))
                overlap_y = max(0.0, min(elem.bbox.y + elem.bbox.h, target_bbox.y + target_bbox.h) - max(elem.bbox.y, target_bbox.y))
                if overlap_x > 0.0 and overlap_y > 0.0:
                    # Overlap detected: permanently wipe text metadata
                    elem.text_content = "[REDACTED]"
                    elem.metadata["redacted"] = True
                    elem.metadata["redaction_id"] = redaction_annot.annotation_id
                    redacted_elements_count += 1

        return redaction_annot, redacted_elements_count

    def create_atomic_backup(self, file_path: str) -> Optional[str]:
        """
        Creates an atomic .bak backup of an existing file prior to committing annotations (SPATIAL-02.2).
        Enforces Rule 7 (delete means recycle bin / preserve originals).
        """
        if not os.path.exists(file_path):
            return None

        bak_path = file_path + ".bak"
        shutil.copy2(file_path, bak_path)
        return bak_path

    def list_annotations(
        self,
        document_id: str,
        page_index: Optional[int] = None,
        annotation_type: Optional[AnnotationType] = None,
    ) -> List[AnnotationItem]:
        """Lists annotations for a document with optional page and type filters."""
        items = self._annotations.get(document_id, [])
        if page_index is not None:
            items = [it for it in items if it.page_index == page_index]
        if annotation_type is not None:
            items = [it for it in items if it.annotation_type == annotation_type]
        return items

    def clear_annotations(self, document_id: str) -> int:
        """Purges all annotations for a document from volatile RAM."""
        count = len(self._annotations.get(document_id, []))
        self._annotations.pop(document_id, None)
        return count
