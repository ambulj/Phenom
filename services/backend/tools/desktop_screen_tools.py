"""
Phenom Desktop Screen Perception & Grounding Tools (Milestone 56.0 - Phase 2).
Registers Safety Engine ToolDefinitions for in-memory spatial OCR perception:
- capture_desktop_perception (Tier 0): Perceive visible text tokens in active window or desktop.
- ground_desktop_target (Tier 0): Resolve natural language text/label query to screen coordinates.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.desktop_vision import (
    ScreenPerceptionResult,
    GroundingMatch,
)
from services.backend.vision.spatial_screen_grounder import SpatialScreenGrounder


# ---------------- 1. CAPTURE DESKTOP PERCEPTION ----------------

class CaptureDesktopPerceptionArgs(BaseModel):
    hwnd: Optional[int] = Field(default=None, description="Window handle (HWND) to perceive. If omitted, uses active window/desktop.")


def preview_capture_desktop_perception(args: Dict[str, Any]) -> str:
    hwnd = args.get("hwnd")
    target = f"HWND {hwnd}" if hwnd else "active window/desktop"
    return f"[Tier 0] Perceive Desktop Screen: Extract visible text tokens from {target} via local OCR"


@registry.register(
    name="capture_desktop_perception",
    tier=0,
    description="Perceive in-memory window or desktop bitmap and extract visible text tokens with bounding boxes",
    args_schema=CaptureDesktopPerceptionArgs,
    preview_fn=preview_capture_desktop_perception,
)
async def capture_desktop_perception(hwnd: Optional[int] = None) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    perception = SpatialScreenGrounder.perceive_window(hwnd=hwnd)
    return {
        "status": "success",
        "perception": perception.model_dump(),
    }


# ---------------- 2. GROUND DESKTOP TARGET ----------------

class GroundDesktopTargetArgs(BaseModel):
    query: str = Field(min_length=1, description="Text label, button title, or visual target query")
    hwnd: Optional[int] = Field(default=None, description="Optional window HWND to restrict grounding")
    fuzzy: bool = Field(default=True, description="Whether to perform case-insensitive substring matching")


def preview_ground_desktop_target(args: Dict[str, Any]) -> str:
    query = args.get("query", "")
    return f"[Tier 0] Ground Target: Resolve target '{query}' to pixel coordinates (X, Y) via UIA and OCR"


@registry.register(
    name="ground_desktop_target",
    tier=0,
    description="Locate accessible UI control or OCR text matching query and return screen pixel coordinates",
    args_schema=GroundDesktopTargetArgs,
    preview_fn=preview_ground_desktop_target,
)
async def ground_desktop_target(
    query: str,
    hwnd: Optional[int] = None,
    fuzzy: bool = True,
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    matches = SpatialScreenGrounder.ground_target(query=query, hwnd=hwnd, fuzzy=fuzzy)
    return {
        "status": "success",
        "query": query,
        "match_count": len(matches),
        "matches": [m.model_dump() for m in matches],
    }
