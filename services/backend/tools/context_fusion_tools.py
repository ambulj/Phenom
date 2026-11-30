"""
Phenom Multi-App Context Fusion Tools (Milestone 57.0 - Phase 3).
Registers Safety Engine ToolDefinitions for harvesting cross-application state:
- capture_active_context_fusion (Tier 0): Fuse real-time active window, browser, editor, and clipboard state.
"""

from typing import Dict, Any
from pydantic import BaseModel

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.context_interop import ContextSnapshot
from services.backend.interop.multi_app_context_harvester import MultiAppContextHarvester


class CaptureActiveContextFusionArgs(BaseModel):
    pass


def preview_capture_active_context_fusion(args: Dict[str, Any]) -> str:
    return "[Tier 0] Capture Context Fusion: Harvest active window, browser tab, editor file, and clipboard snapshot"


@registry.register(
    name="capture_active_context_fusion",
    tier=0,
    description="Harvest and fuse active Windows desktop context (foreground application, open editor file, browser state, clipboard)",
    args_schema=CaptureActiveContextFusionArgs,
    preview_fn=preview_capture_active_context_fusion,
)
async def capture_active_context_fusion() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    snapshot = MultiAppContextHarvester.harvest_context()
    return {
        "status": "success",
        "snapshot": snapshot.model_dump(),
    }
