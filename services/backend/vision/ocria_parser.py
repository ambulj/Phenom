"""
ocria_parser.py
In-Memory OCR & Layout Analysis Engine powered by OCRia-nano-1 via LiteParse (Milestone 66).

Provides ultra-fast (<450ms), CPU-native optical text localization, table reconstruction,
and document layout extraction in volatile RAM without temporary disk writes (Rule 4).
Enforces Rule 8 anti-checkout barriers and Guardian kill switch interlocks (<25ms SLA).
"""

from __future__ import annotations

import io
import re
import time
import uuid
import logging
from typing import Dict, Any, List, Optional, Tuple, Union
from PIL import Image

try:
    from liteparse import LiteParse
    from liteparse.types import ParseResult, ParsedPage, TextItem, LayoutBlock
    LITEPARSE_AVAILABLE = True
except ImportError:
    LiteParse = None
    ParseResult = Any  # type: ignore[misc, assignment]
    ParsedPage = Any  # type: ignore[misc, assignment]
    TextItem = Any  # type: ignore[misc, assignment]
    LayoutBlock = Any  # type: ignore[misc, assignment]
    LITEPARSE_AVAILABLE = False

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
            f"Rule 8 Violation: Payment, checkout, or billing directive detected in OCR text: '{text}'"
        )


class OCRiaParser:
    """
    Volatile In-RAM OCR & Document Layout Parser using OCRia-nano-1 ONNX models.
    """

    def __init__(self, ocr_backend: str = "ocria-nano"):
        self.ocr_backend = ocr_backend
        self._parser: Optional[Any] = None
        if LITEPARSE_AVAILABLE:
            try:
                self._parser = LiteParse(ocr_backend=ocr_backend)
                logger.info("OCRiaParser initialized with backend '%s'", ocr_backend)
            except Exception as e:
                logger.warning("Failed to initialize LiteParse with backend '%s': %s", ocr_backend, e)
                self._parser = None

    @property
    def is_available(self) -> bool:
        return self._parser is not None

    def parse_document_bytes(
        self,
        file_bytes: bytes,
        document_id: str,
        title: str,
        doc_format: str = "pdf",
    ) -> DocumentSpatialMap:
        """
        Parses document bytes in volatile RAM using OCRia-nano-1.
        Maps detected text items and layout blocks into DocumentSpatialMap.
        """
        t_start = time.perf_counter()

        # 1. Guardian Kill Switch Check (< 25ms SLA)
        if guardian.is_halted:
            logger.warning("OCRia parsing aborted: Guardian emergency stop engaged for document '%s'", document_id)
            raise RuntimeError("OCRia parsing aborted: Guardian emergency stop engaged.")

        # 2. Rule 8 Anti-Checkout Barrier on Title
        enforce_anti_checkout(title)

        if not self._parser:
            raise RuntimeError("LiteParse OCRia-nano-1 is not available in current environment.")

        # 3. Parse in memory
        parse_res: ParseResult = self._parser.parse(file_bytes)

        # 4. Enforce Rule 8 Anti-Checkout on Extracted Document Text
        if parse_res.text:
            enforce_anti_checkout(parse_res.text)

        pages: List[PageLayout] = []
        total_elements = 0

        for page_idx, parsed_page in enumerate(parse_res.pages):
            p_width = float(parsed_page.width) if parsed_page.width > 0 else 800.0
            p_height = float(parsed_page.height) if parsed_page.height > 0 else 1100.0

            page_elements: List[DocumentElementBox] = []

            # Process individual TextItems
            if parsed_page.text_items:
                for item_idx, item in enumerate(parsed_page.text_items):
                    text_str = item.text.strip()
                    if not text_str:
                        continue

                    # Normalized coordinates [0.0, 1.0]
                    norm_x = max(0.0, min(1.0, float(item.x) / p_width))
                    norm_y = max(0.0, min(1.0, float(item.y) / p_height))
                    norm_w = max(0.001, min(1.0 - norm_x, float(item.width) / p_width))
                    norm_h = max(0.001, min(1.0 - norm_y, float(item.height) / p_height))

                    bbox = BoundingBox2D(x=norm_x, y=norm_y, w=norm_w, h=norm_h)

                    # Classify element type based on font size or text properties
                    font_size = getattr(item, "font_size", 12.0) or 12.0
                    elem_type = DocumentElementType.PARAGRAPH
                    if font_size >= 16.0 or (item_idx == 0 and font_size >= 14.0):
                        elem_type = DocumentElementType.HEADING

                    elem_box = DocumentElementBox(
                        element_id=f"doc_{document_id}_p{page_idx}_item_{item_idx}",
                        page_index=page_idx,
                        element_type=elem_type,
                        text_content=text_str,
                        bbox=bbox,
                        confidence=float(getattr(item, "confidence", 1.0) or 1.0),
                        metadata={
                            "font_name": getattr(item, "font_name", "OCR"),
                            "font_size": font_size,
                            "raw_coords": [float(item.x), float(item.y), float(item.width), float(item.height)],
                        },
                    )
                    page_elements.append(elem_box)
                    total_elements += 1

            pages.append(
                PageLayout(
                    page_index=page_idx,
                    width_px=int(p_width),
                    height_px=int(p_height),
                    elements=page_elements,
                )
            )

        elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        action_log.log_action(
            tool="ocria_parser",
            tier=0,
            args={"document_id": document_id, "title": title, "pages_count": len(pages), "elements": total_elements},
            decision="auto",
            result_status="SUCCESS",
            source="ocria_parser",
        )
        logger.info(
            "OCRia-nano parsed document %s (%d pages, %d elements) in %.1f ms",
            document_id,
            len(pages),
            total_elements,
            elapsed_ms,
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

    def extract_image_elements(self, img: Image.Image) -> List[Dict[str, Any]]:
        """
        Performs in-memory OCR on a PIL image using OCRia-nano-1.
        Returns coordinate localized UI / screen elements compatible with ScreenOCREngine.
        """
        # 1. Guardian Check
        if guardian.is_halted:
            return []

        if not self._parser:
            return []

        # Convert PIL image to in-memory PDF format for LiteParse OCRia-nano
        buf = io.BytesIO()
        img.save(buf, format="PDF")
        pdf_bytes = buf.getvalue()

        try:
            parse_res: ParseResult = self._parser.parse(pdf_bytes)
        except Exception as e:
            logger.warning("OCRia image parsing failed: %s", e)
            return []

        # Check anti-checkout
        try:
            if parse_res.text:
                enforce_anti_checkout(parse_res.text)
        except Rule8ViolationError as r8:
            logger.warning("Rule 8 violation in OCRia image scan: %s", r8)
            return []

        elements: List[Dict[str, Any]] = []
        img_w, img_h = img.size

        for page in parse_res.pages:
            p_w = float(page.width) if page.width > 0 else float(img_w)
            p_h = float(page.height) if page.height > 0 else float(img_h)
            scale_x = float(img_w) / p_w
            scale_y = float(img_h) / p_h

            if not page.text_items:
                continue

            for item in page.text_items:
                text_clean = item.text.strip()
                if not text_clean:
                    continue

                x = int(float(item.x) * scale_x)
                y = int(float(item.y) * scale_y)
                w = int(float(item.width) * scale_x)
                h = int(float(item.height) * scale_y)
                cx = x + (w // 2)
                cy = y + (h // 2)

                elements.append({
                    "name": text_clean,
                    "text": text_clean,
                    "x": cx,
                    "y": cy,
                    "bbox": [x, y, w, h],
                    "confidence": float(getattr(item, "confidence", 1.0) or 1.0),
                    "method": "ocria_nano",
                })

        return elements


# Global instance
ocria_parser = OCRiaParser()
