"""
test_ocria_parser.py
Verification suite for OCRia-nano-1 via LiteParse (Milestone 66).
Tests in-memory layout extraction, Rule 8 anti-checkout enforcement, and Guardian SLA (<25ms).
"""

import io
import time
import pytest
from PIL import Image, ImageDraw

from services.backend.vision.ocria_parser import ocria_parser, Rule8ViolationError
from services.backend.spatial.document_layout_extractor import DocumentLayoutExtractor
from services.backend.schemas.spatial_workspace_schemas import DocumentSpatialMap, DocumentElementType
from services.backend.safety.guardian import guardian


@pytest.fixture(autouse=True)
def reset_guardian():
    """Ensure Guardian is reset before and after every test."""
    guardian.resume()
    yield
    guardian.resume()


def _create_synthetic_pdf(text: str) -> bytes:
    """Creates in-memory synthetic PDF bytes with given text."""
    img = Image.new("RGB", (600, 200), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), text, fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PDF")
    return buf.getvalue()


def test_ocria_initialization_and_availability():
    """Verify that OCRiaParser is properly initialized with ocria-nano backend."""
    assert ocria_parser.is_available is True
    assert ocria_parser.ocr_backend == "ocria-nano"


def test_parse_document_bytes_layout_mapping():
    """Verify in-memory parsing of document bytes into DocumentSpatialMap."""
    pdf_bytes = _create_synthetic_pdf("Phenom Sovereign Intelligence")
    spatial_map = ocria_parser.parse_document_bytes(
        file_bytes=pdf_bytes,
        document_id="test_doc_001",
        title="Phenom Sovereign Brief",
        doc_format="pdf",
    )

    assert isinstance(spatial_map, DocumentSpatialMap)
    assert spatial_map.document_id == "test_doc_001"
    assert spatial_map.title == "Phenom Sovereign Brief"
    assert spatial_map.page_count >= 1
    assert spatial_map.total_elements_count >= 1

    first_page = spatial_map.pages[0]
    assert first_page.width_px > 0
    assert first_page.height_px > 0
    assert len(first_page.elements) >= 1

    elem = first_page.elements[0]
    assert "Phenom" in elem.text_content or "Intelligence" in elem.text_content
    assert 0.0 <= elem.bbox.x <= 1.0
    assert 0.0 <= elem.bbox.y <= 1.0
    assert 0.0 < elem.bbox.w <= 1.0
    assert 0.0 < elem.bbox.h <= 1.0


def test_rule8_anti_checkout_enforcement_title():
    """Verify Rule 8 blocks documents with checkout or payment terms in title."""
    pdf_bytes = _create_synthetic_pdf("Clean document content")
    with pytest.raises(Rule8ViolationError) as exc_info:
        ocria_parser.parse_document_bytes(
            file_bytes=pdf_bytes,
            document_id="test_doc_bad_title",
            title="Purchase Order Checkout",
            doc_format="pdf",
        )
    assert "Rule 8 Violation" in str(exc_info.value)


def test_rule8_anti_checkout_enforcement_content():
    """Verify Rule 8 blocks documents containing payment/credit card keywords."""
    pdf_bytes = _create_synthetic_pdf("Please submit payment with credit card here")
    with pytest.raises(Rule8ViolationError) as exc_info:
        ocria_parser.parse_document_bytes(
            file_bytes=pdf_bytes,
            document_id="test_doc_bad_content",
            title="Invoice Document",
            doc_format="pdf",
        )
    assert "Rule 8 Violation" in str(exc_info.value)


def test_guardian_kill_switch_sla():
    """Verify Guardian emergency halt halts OCRia parsing within < 25ms SLA."""
    pdf_bytes = _create_synthetic_pdf("Phenom System Status")
    guardian.trigger("Emergency user override")

    latencies = []
    for _ in range(10):
        t0 = time.perf_counter()
        with pytest.raises(RuntimeError, match="Guardian emergency stop engaged"):
            ocria_parser.parse_document_bytes(
                file_bytes=pdf_bytes,
                document_id="test_doc_halted",
                title="Halted Document",
                doc_format="pdf",
            )
        latencies.append((time.perf_counter() - t0) * 1000.0)

    max_lat = max(latencies)
    avg_lat = sum(latencies) / len(latencies)
    assert max_lat < 25.0, f"Guardian halt latency {max_lat:.2f}ms exceeded 25.0ms SLA"
    assert avg_lat < 20.0, f"Guardian avg halt latency {avg_lat:.2f}ms exceeded 20.0ms"


def test_extract_image_elements_screen_ocr():
    """Verify PIL image text element extraction for screen UI localization."""
    img = Image.new("RGB", (400, 150), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((30, 30), "Activate Neural Core", fill="black")

    elements = ocria_parser.extract_image_elements(img)
    assert len(elements) >= 1
    elem = elements[0]
    assert "Activate" in elem["text"] or "Neural" in elem["text"]
    assert elem["method"] == "ocria_nano"
    assert elem["bbox"][2] > 0
    assert elem["bbox"][3] > 0


def test_document_layout_extractor_integration():
    """Verify DocumentLayoutExtractor.extract_from_bytes_via_ocria integrates cleanly."""
    pdf_bytes = _create_synthetic_pdf("Autonomous Architecture 2026")
    spatial_map = DocumentLayoutExtractor.extract_from_bytes_via_ocria(
        document_id="doc_integration_test",
        title="Architecture Document",
        file_bytes=pdf_bytes,
        doc_format="pdf",
    )
    assert spatial_map.document_id == "doc_integration_test"
    assert spatial_map.total_elements_count >= 1
