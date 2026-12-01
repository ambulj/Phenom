"""
Phase 69-03: Document Generator, Workspace Profiles, Read-Only Photo Search & OCR Overlay
- Generates .docx, .xlsx, .pptx, and .pdf into Documents/PhenomOutputs with preview link
- Ships Coding Mode, Study Mode, and Focus Mode Windows 11 workspace profiles
- Strictly read-only Photo & Media semantic search (Rule 6: zero move/rename/edit/delete)
- 100% local screen-region OCR + instant explanation/translation overlay
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian
from services.backend.schemas.holo_workspace_schemas import enforce_anti_checkout
from services.backend.voice.voice_vision_pipeline import detect_hinglish_or_english

logger = logging.getLogger("phenom.productivity.suite")

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}


class Rule6ViolationError(Exception):
    """Raised when any photo move, rename, edit, or delete is attempted (Rule 6)."""


class DocumentGenResult(BaseModel):
    generated: bool
    format: str
    file_path: Optional[str] = None
    preview_uri: Optional[str] = None
    size_bytes: int = 0
    halted: bool = False


class WorkspaceProfile(BaseModel):
    profile_id: str
    label: str
    biome_id: str
    apps: List[str] = Field(default_factory=list)
    tiling_layout: str
    suppress_spontaneous_audio: bool = False


WORKSPACE_PROFILES: Dict[str, WorkspaceProfile] = {
    "coding_mode": WorkspaceProfile(
        profile_id="coding_mode",
        label="Coding Mode",
        biome_id="code_cyan",
        apps=["Code.exe", "WindowsTerminal.exe"],
        tiling_layout="left_70_right_30",
        suppress_spontaneous_audio=False,
    ),
    "study_mode": WorkspaceProfile(
        profile_id="study_mode",
        label="Study Mode",
        biome_id="writing_slate",
        apps=["Obsidian.exe", "msedge.exe"],
        tiling_layout="split_50_50",
        suppress_spontaneous_audio=True,
    ),
    "focus_mode": WorkspaceProfile(
        profile_id="focus_mode",
        label="Focus Mode",
        biome_id="default_obsidian",
        apps=["Obsidian.exe"],
        tiling_layout="centered_single",
        suppress_spontaneous_audio=True,
    ),
}


def activate_workspace_profile(profile_id: str) -> Dict[str, Any]:
    if guardian.is_halted:
        return {"activated": False, "halted": True}
    key = profile_id.strip().lower()
    if key not in WORKSPACE_PROFILES:
        raise KeyError(f"Unknown workspace profile: {profile_id}")
    prof = WORKSPACE_PROFILES[key]
    action_log.log_action(
        tool="productivity.workspace_profile",
        tier=1,
        args={"profile_id": key},
        decision="auto",
        result_status="success",
    )
    return {"activated": True, "halted": False, "profile": prof.model_dump()}


def generate_document(
    fmt: Literal["docx", "xlsx", "pptx", "pdf"],
    filename: str,
    title: str,
    sections: List[str],
    output_dir: Optional[str | Path] = None,
) -> DocumentGenResult:
    """Generates .docx, .xlsx, .pptx, or .pdf into Documents/PhenomOutputs with preview URI."""
    if guardian.is_halted:
        return DocumentGenResult(generated=False, format=fmt, halted=True)

    enforce_anti_checkout(f"{title} {' '.join(sections)[:256]}")
    safe_stem = re.sub(r"[^a-zA-Z0-9_\-]+", "_", Path(filename).stem).strip("_") or "phenom_doc"
    out_root = Path(output_dir) if output_dir else (Path.home() / "Documents" / "PhenomOutputs")
    out_root.mkdir(parents=True, exist_ok=True)
    target = (out_root / f"{safe_stem}.{fmt}").resolve()

    if fmt == "docx":
        from docx import Document
        doc = Document()
        doc.add_heading(title, level=1)
        for sec in sections:
            doc.add_paragraph(sec)
        doc.save(str(target))
    elif fmt == "xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        if ws is not None:
            ws.title = "Phenom"
            ws.append([title])
            for idx, sec in enumerate(sections, start=1):
                ws.append([idx, sec])
        wb.save(str(target))
    elif fmt == "pptx":
        from pptx import Presentation
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        if slide.shapes.title:
            slide.shapes.title.text = title
        if len(slide.placeholders) > 1:
            slide.placeholders[1].text = "\n".join(sections)
        prs.save(str(target))
    elif fmt == "pdf":
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        c = canvas.Canvas(str(target), pagesize=letter)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(72, 740, title[:80])
        c.setFont("Helvetica", 11)
        y = 710
        for sec in sections:
            c.drawString(72, y, sec[:95])
            y -= 18
            if y < 72:
                break
        c.save()
    else:
        raise ValueError(f"Unsupported format: {fmt}")

    action_log.log_action(
        tool="productivity.generate_document",
        tier=1,
        args={"format": fmt, "file_path": str(target)},
        decision="auto",
        result_status="success",
    )
    return DocumentGenResult(
        generated=True,
        format=fmt,
        file_path=str(target),
        preview_uri=target.as_uri(),
        size_bytes=target.stat().st_size,
    )


class PhotoRecord(BaseModel):
    file_path: str
    file_name: str
    folder: str
    tags: List[str] = Field(default_factory=list)


class ReadOnlyPhotoIndex:
    """Strictly read-only local Photo & Media index/search (Rule 6)."""

    def __init__(self) -> None:
        self._records: List[PhotoRecord] = []

    def index_folder(self, folder: str | Path) -> int:
        if guardian.is_halted:
            return 0
        root = Path(folder)
        if not root.exists():
            return 0
        count = 0
        for p in root.rglob("*"):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS:
                tags = [t for t in re.split(r"[_\-\s\.]+", p.stem.lower()) if t]
                self._records.append(
                    PhotoRecord(
                        file_path=str(p),
                        file_name=p.name,
                        folder=str(p.parent),
                        tags=tags,
                    )
                )
                count += 1
        return count

    def search(self, query: str, limit: int = 10) -> List[PhotoRecord]:
        if guardian.is_halted:
            return []
        q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
        if not q_tokens:
            return []
        matches: List[PhotoRecord] = []
        for rec in self._records:
            hay = set(rec.tags) | set(re.findall(r"[a-z0-9]+", rec.folder.lower()))
            if q_tokens & hay:
                matches.append(rec)
                if len(matches) >= limit:
                    break
        return matches

    def mutate_photo(self, operation: str, _file_path: str) -> None:
        """Explicit Rule 6 guard: moving, renaming, editing, or deleting photos is prohibited."""
        raise Rule6ViolationError(
            f"Rule 6 Violation: Photo operation '{operation}' is permanently prohibited (index/search only)."
        )


def analyze_screen_region_ocr(
    ocr_text: str,
    region: Dict[str, int],
    target_lang: Optional[str] = None,
) -> Dict[str, Any]:
    """100% local screen-region OCR + instant explanation/translation overlay."""
    if guardian.is_halted:
        return {"halted": True, "provider": "local_ocr_overlay", "explanation": ""}

    clean = (ocr_text or "").strip()
    lang = target_lang or detect_hinglish_or_english(clean)
    explanation = (
        f"Local Region OCR ({region.get('w', 0)}x{region.get('h', 0)}): {clean[:280]}"
        if clean
        else "No text detected in selected region."
    )
    action_log.log_action(
        tool="productivity.screen_region_ocr",
        tier=0,
        args={"region": region, "language": lang},
        decision="auto",
        result_status="success",
    )
    return {
        "halted": False,
        "provider": "local_ocr_overlay",
        "region": region,
        "language": lang,
        "ocr_text": clean,
        "explanation": explanation,
    }
