"""System, UI Biome/Widgets, Runtime Profile & Diagnostics Router (Phase 71-02)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.backend.ui.biome_engine import biome_engine
from services.backend.ui.cyber_widgets import (
    WidgetLayoutItem,
    get_system_sentinel_vitals,
    widget_layout_store,
)

router = APIRouter(tags=["system"])


class WidgetLayoutSavePayload(BaseModel):
    monitor_id: str = "primary"
    widgets: List[WidgetLayoutItem]


@router.get("/api/ui/biome")
async def get_active_biome(process_name: str = "", window_title: str = ""):
    """Resolves active CyberHUD biome theme for foreground context (Phase 66-04)."""
    return biome_engine.resolve_biome(process_name=process_name, window_title=window_title).model_dump()


@router.get("/api/ui/widgets")
async def get_cyber_widgets(monitor_id: str = "primary"):
    """Loads persisted Cyber-Widget grid layout (Phase 66-05)."""
    try:
        return {
            "monitor_id": monitor_id,
            "widgets": [w.model_dump() for w in widget_layout_store.load_layout(monitor_id)],
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/api/ui/widgets")
async def save_cyber_widgets(payload: WidgetLayoutSavePayload):
    """Saves Cyber-Widget grid layout with 16px snap & .bak backup (Phase 66-05)."""
    try:
        saved = widget_layout_store.save_layout(payload.monitor_id, payload.widgets)
        return {"status": "ok", "widgets": [w.model_dump() for w in saved]}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.get("/api/system/sentinel-strip")
async def get_sentinel_strip():
    """Returns live CPU%, RAM, VRAM, and Ollama/VoiceStudio/Telegram readiness (Phase 66-05)."""
    return get_system_sentinel_vitals().model_dump()


@router.get("/api/runtime/profile")
async def get_runtime_profile():
    """Returns live CPU, RAM, GPU VRAM, and budget compliance (Phase 68-01)."""
    from services.backend.runtime.profiler import profile_runtime

    return profile_runtime().model_dump()


@router.get("/api/system/onboarding-readiness")
async def onboarding_readiness_endpoint():
    """Returns GPU, Ollama, Telegram, and Gmail readiness for first-run wizard (Phase 68-04)."""
    from services.backend.packaging.onboarding_readiness import check_onboarding_readiness

    return check_onboarding_readiness().model_dump()


@router.post("/api/system/diagnostics/export")
async def export_diagnostics_endpoint():
    """Exports a Rule 11-redacted diagnostics zip to Documents/PhenomDiagnostics (Phase 69-01)."""
    from services.backend.packaging.diagnostics_bundle import export_redacted_diagnostics_zip

    return export_redacted_diagnostics_zip().model_dump()


@router.get("/api/system/hardware-benchmark")
async def hardware_benchmark_endpoint():
    """Benchmarks installed CUDA, Ollama, and VoiceStudio without auto-pulling (Phase 69-01)."""
    from services.backend.packaging.diagnostics_bundle import run_rtx3050_benchmark

    return run_rtx3050_benchmark().model_dump()


@router.get("/api/system/security-health")
async def security_health_endpoint():
    """Returns SQLCipher + Credential Manager health without exposing secrets (Phase 69-04)."""
    from services.backend.safety.red_team_audit import check_sqlcipher_and_credential_health

    return check_sqlcipher_and_credential_health().model_dump()
