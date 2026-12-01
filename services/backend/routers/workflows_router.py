"""Autonomous Workflows & Productivity Suite Router (Phase 71-02)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["workflows_productivity"])


class GenerateDocPayload(BaseModel):
    fmt: str
    filename: str
    title: str
    sections: List[str] = []


class RegionOCRPayload(BaseModel):
    ocr_text: str
    region: Dict[str, int]
    target_lang: Optional[str] = None


@router.post("/api/workflows/dream-consolidate")
async def dream_consolidate_endpoint(force: bool = False):
    """Runs idle + quiet-hours DreamEngine consolidation with .db.bak backup (Phase 69-02)."""
    from services.backend.memory.visual_store import visual_store
    from services.backend.orchestrator.autonomous_workflows import IdleDreamConsolidator

    return IdleDreamConsolidator.run_consolidation(
        db_path=visual_store.db_path,
        force=force,
        prune_fn=lambda: visual_store.prune_older_than(days=7),
    ).model_dump()


@router.post("/api/workflows/repo-poll")
async def repo_poll_endpoint():
    """Runs a 5-min quiet-hours-aware Git/CI watcher poll (Phase 69-02)."""
    from services.backend.orchestrator.autonomous_workflows import RepoCIWatcher

    watcher = RepoCIWatcher()
    repo_root = Path(__file__).resolve().parents[3]
    return (await watcher.poll_once(repo_path=repo_root)).model_dump()


@router.post("/api/productivity/generate-doc")
async def generate_doc_endpoint(payload: GenerateDocPayload):
    """Generates .docx/.xlsx/.pptx/.pdf into Documents/PhenomOutputs (Phase 69-03)."""
    from services.backend.productivity.suite import generate_document

    return generate_document(
        fmt=payload.fmt,  # type: ignore[arg-type]
        filename=payload.filename,
        title=payload.title,
        sections=payload.sections,
    ).model_dump()


@router.post("/api/productivity/workspace-profile")
async def workspace_profile_endpoint(profile_id: str):
    """Activates Coding/Study/Focus Windows 11 workspace profile (Phase 69-03)."""
    from services.backend.productivity.suite import activate_workspace_profile

    return activate_workspace_profile(profile_id)


@router.post("/api/productivity/region-ocr")
async def region_ocr_endpoint(payload: RegionOCRPayload):
    """100% local screen-region OCR + explanation overlay (Phase 69-03)."""
    from services.backend.productivity.suite import analyze_screen_region_ocr

    return analyze_screen_region_ocr(payload.ocr_text, payload.region, payload.target_lang)
