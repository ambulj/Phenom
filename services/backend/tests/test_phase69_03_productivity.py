"""
Phase 69-03: Document Generator, Workspace Profiles, Read-Only Photo Search & OCR Overlay Tests
Covers REQ-6903-1, REQ-6903-2, REQ-6903-3, and REQ-6903-4.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from services.backend.productivity.suite import (
    WORKSPACE_PROFILES,
    ReadOnlyPhotoIndex,
    Rule6ViolationError,
    activate_workspace_profile,
    analyze_screen_region_ocr,
    generate_document,
)
from services.backend.safety.guardian import guardian


@pytest.mark.parametrize("fmt", ["docx", "xlsx", "pptx", "pdf"])
def test_generate_all_document_formats(tmp_path: Path, fmt: str):
    guardian.resume()
    res = generate_document(
        fmt=fmt,  # type: ignore[arg-type]
        filename="quarterly_report",
        title="Phenom Q4 Report",
        sections=["Section 1: Summary", "Section 2: Metrics"],
        output_dir=tmp_path,
    )
    assert res.generated is True
    assert res.file_path is not None
    assert Path(res.file_path).exists()
    assert res.preview_uri is not None and res.preview_uri.startswith("file:///")
    assert res.size_bytes > 0


def test_workspace_profiles_and_rule6_readonly_photo_search(tmp_path: Path):
    guardian.resume()
    for pid in ("coding_mode", "study_mode", "focus_mode"):
        assert pid in WORKSPACE_PROFILES
        res = activate_workspace_profile(pid)
        assert res["activated"] is True

    photos_dir = tmp_path / "Photos"
    photos_dir.mkdir()
    img = photos_dir / "mountain_sunset_2026.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n")

    idx = ReadOnlyPhotoIndex()
    assert idx.index_folder(photos_dir) == 1
    found = idx.search("sunset")
    assert len(found) == 1
    assert found[0].file_name == "mountain_sunset_2026.png"

    for op in ("move", "rename", "edit", "delete"):
        with pytest.raises(Rule6ViolationError):
            idx.mutate_photo(op, str(img))


def test_region_ocr_overlay_and_50_cycle_guardian_sla():
    guardian.resume()
    overlay = analyze_screen_region_ocr(
        "TypeError: cannot read property of undefined",
        {"x": 100, "y": 200, "w": 420, "h": 120},
    )
    assert overlay["provider"] == "local_ocr_overlay"
    assert "420x120" in overlay["explanation"]

    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger("phase69_03_sla")
        res = analyze_screen_region_ocr("secret", {"x": 0, "y": 0, "w": 10, "h": 10})
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        guardian.resume()
        assert res["halted"] is True
        assert elapsed_ms < 25.0
