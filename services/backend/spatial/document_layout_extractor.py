"""
document_layout_extractor.py
Volatile In-RAM Multi-Modal Document Spatial Layout & Bounding Box Extractor (Milestone 65).
Extracts normalized geometric bounding boxes for paragraphs, headings, tables, and figures
without persisting temporary pixel or intermediate files to disk (Rule 4).
Enforces Rule 8 anti-checkout barriers and Guardian kill switch interlocks.
"""

from __future__ import annotations

import re
import time
import uuid
import logging
from typing import Dict, Any, List, Optional, Tuple

from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    DocumentElementType,
    DocumentElementBox,
    PageLayout,
    DocumentSpatialMap,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)


class Rule8ViolationError(Exception):
    """Raised when document content or query violates Rule 8 anti-checkout restrictions."""
    pass


_CHECKOUT_PATTERN = re.compile(
    r"(?i)(?:\b|_)(checkout|pay|payment|purchase|buy|order|credit.?card|cvv|billing|stripe|paypal)(?:\b|_)",
)


def enforce_anti_checkout(text: str) -> None:
    """Enforces Rule 8 anti-checkout restrictions on document text or queries."""
    if _CHECKOUT_PATTERN.search(text):
        raise Rule8ViolationError(
            f"Rule 8 Violation: Payment, checkout, or billing directive detected in document workspace: '{text}'"
        )


class DocumentLayoutExtractor:
    """Extracts geometric layout maps and element bounding boxes in volatile RAM."""

    @classmethod
    def extract_from_bytes_via_ocria(
        cls,
        document_id: str,
        title: str,
        file_bytes: bytes,
        doc_format: str = "pdf",
    ) -> DocumentSpatialMap:
        """
        Extracts spatial layout and bounding boxes directly from raw PDF/document bytes
        using OCRia-nano-1 via LiteParse in volatile RAM.
        """
        from services.backend.vision.ocria_parser import ocria_parser
        return ocria_parser.parse_document_bytes(
            file_bytes=file_bytes,
            document_id=document_id,
            title=title,
            doc_format=doc_format,
        )

    @classmethod
    def extract_from_structured_content(
        cls,
        document_id: str,
        title: str,
        doc_format: str,
        content_sections: List[Dict[str, Any]],
        page_width_px: int = 800,
        page_height_px: int = 1100,
    ) -> DocumentSpatialMap:
        """
        Extracts normalized spatial bounding boxes from structured document sections
        in volatile RAM within < 50ms SLA.
        """
        t_start = time.perf_counter()

        # 1. Guardian Emergency Stop Check (< 25ms SLA)
        if guardian.is_halted:
            action_log.log_action(
                tool="document_layout_extractor",
                tier=0,
                args={"document_id": document_id, "title": title, "error": "Guardian kill switch is active"},
                decision="denied",
                result_status="FAILED",
                source="spatial_workspace",
            )
            raise RuntimeError("Document layout extraction aborted: Guardian emergency stop engaged.")

        # 2. Rule 8 Anti-Checkout Barrier
        enforce_anti_checkout(title)
        for sec in content_sections:
            text_probe = sec.get("text", "") or sec.get("heading", "") or ""
            enforce_anti_checkout(text_probe)

        pages: List[PageLayout] = []
        current_page_idx = 0
        current_page_elements: List[DocumentElementBox] = []

        # Current normalized vertical cursor on page (0.05 margin)
        cursor_y = 0.06
        margin_x = 0.08
        content_width = 0.84

        for idx, sec in enumerate(content_sections):
            sec_type_str = sec.get("type", "paragraph").lower()
            text = sec.get("text", "")

            # Determine element type
            if sec_type_str in ("heading", "title", "header"):
                elem_type = DocumentElementType.HEADING
                box_h = 0.05
            elif sec_type_str == "table":
                elem_type = DocumentElementType.TABLE
                rows_count = len(sec.get("rows", [])) or 4
                box_h = min(0.35, max(0.12, rows_count * 0.04))
            elif sec_type_str in ("figure", "image", "chart"):
                elem_type = DocumentElementType.FIGURE
                box_h = 0.22
            elif sec_type_str in ("signature", "signature_block"):
                elem_type = DocumentElementType.SIGNATURE_BLOCK
                box_h = 0.08
            elif sec_type_str == "callout":
                elem_type = DocumentElementType.CALLOUT
                box_h = 0.08
            else:
                elem_type = DocumentElementType.PARAGRAPH
                # Estimate height based on character count
                approx_lines = max(1, len(text) // 80)
                box_h = min(0.30, max(0.04, approx_lines * 0.028))

            # Page break simulation if element exceeds page height (leaving 0.06 bottom margin)
            if cursor_y + box_h > 0.94 and current_page_elements:
                pages.append(
                    PageLayout(
                        page_index=current_page_idx,
                        width_px=page_width_px,
                        height_px=page_height_px,
                        elements=current_page_elements,
                    )
                )
                current_page_idx += 1
                current_page_elements = []
                cursor_y = 0.06

            elem_id = sec.get("id") or f"elem-{current_page_idx}-{len(current_page_elements) + 1}"
            bbox = BoundingBox2D(
                x=round(margin_x, 3),
                y=round(cursor_y, 3),
                w=round(content_width, 3),
                h=round(box_h, 3),
            )

            current_page_elements.append(
                DocumentElementBox(
                    element_id=elem_id,
                    page_index=current_page_idx,
                    element_type=elem_type,
                    text_content=text[:250],
                    bbox=bbox,
                    confidence=1.0,
                    metadata={"index": idx, "section_type": sec_type_str},
                )
            )

            # Advance vertical cursor with spacing
            cursor_y += box_h + 0.02

        # Append final page
        if current_page_elements or not pages:
            pages.append(
                PageLayout(
                    page_index=current_page_idx,
                    width_px=page_width_px,
                    height_px=page_height_px,
                    elements=current_page_elements,
                )
            )

        total_elements = sum(len(p.elements) for p in pages)
        latency_ms = (time.perf_counter() - t_start) * 1000.0

        # ActionLog Auditing (Rule 2 & Rule 11: omit raw text/bodies)
        action_log.log_action(
            tool="document_layout_extractor",
            tier=0,
            args={
                "document_id": document_id,
                "format": doc_format,
                "page_count": len(pages),
                "total_elements": total_elements,
                "latency_ms": round(latency_ms, 2),
            },
            decision="approved",
            result_status="SUCCESS",
            source="spatial_workspace",
        )

        return DocumentSpatialMap(
            document_id=document_id,
            title=title,
            format=doc_format,
            page_count=len(pages),
            pages=pages,
            created_at=time.time(),
            total_elements_count=total_elements,
        )

    @classmethod
    def find_elements_by_query(
        cls,
        spatial_map: DocumentSpatialMap,
        query: str,
        element_type: Optional[DocumentElementType] = None,
    ) -> List[DocumentElementBox]:
        """Searches document elements by text matching and optional element type filtering."""
        enforce_anti_checkout(query)
        q_lower = query.strip().lower()
        results: List[DocumentElementBox] = []

        for page in spatial_map.pages:
            for elem in page.elements:
                if element_type and elem.element_type != element_type:
                    continue
                if q_lower in elem.text_content.lower():
                    results.append(elem)

        return results
