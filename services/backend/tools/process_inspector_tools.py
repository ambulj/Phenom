"""
Phenom Process Tree Inspector Tools (Milestone 59.0 - Phase 2).
Registers Safety Engine ToolDefinitions for inspecting processes and detecting hung windows:
- inspect_process_tree (Tier 0): Query top CPU and memory consumers, process counts, and hung window alerts.
- detect_hung_desktop_windows (Tier 0): Test top-level window responsiveness via IsHungAppWindow in sub-100ms.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.sentinel.process_tree_inspector import ProcessTreeInspector


class InspectProcessTreeArgs(BaseModel):
    limit: int = Field(default=10, ge=1, le=50, description="Max items per resource ranking list")


def preview_inspect_process_tree(args: Dict[str, Any]) -> str:
    limit = args.get("limit", 10)
    return f"[Tier 0] Inspect Process Tree: Query top {limit} CPU and RAM consumers"


@registry.register(
    name="inspect_process_tree",
    tier=0,
    description="Inspect host process hierarchy, identifying top CPU/RAM consuming applications and protected services",
    args_schema=InspectProcessTreeArgs,
    preview_fn=preview_inspect_process_tree,
)
async def inspect_process_tree(limit: int = 10) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    snapshot = ProcessTreeInspector.inspect_process_tree(limit=limit)
    return {
        "status": "success",
        "result": snapshot.model_dump(),
    }


class DetectHungDesktopWindowsArgs(BaseModel):
    pass


def preview_detect_hung_desktop_windows(args: Dict[str, Any]) -> str:
    return "[Tier 0] Detect Hung Desktop Windows: Check responsiveness of desktop application windows"


@registry.register(
    name="detect_hung_desktop_windows",
    tier=0,
    description="Scan open desktop windows and detect unresponsive or frozen applications via Win32 IsHungAppWindow",
    args_schema=DetectHungDesktopWindowsArgs,
    preview_fn=preview_detect_hung_desktop_windows,
)
async def detect_hung_desktop_windows() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    hung = ProcessTreeInspector.detect_hung_windows()
    return {
        "status": "success",
        "result": [h.model_dump() for h in hung],
    }
