"""
Phenom Windows UI Automation Tools (Milestone 56.0 - Phase 1).
Registers Safety Engine ToolDefinitions for native desktop window & UIA control inspection:
- get_active_desktop_window (Tier 0): Inspect active foreground desktop window metadata.
- list_desktop_windows (Tier 0): List open top-level application windows.
- inspect_window_uia_controls (Tier 0): Walk the UIA accessibility tree for a given window.
- find_desktop_control (Tier 0): Query accessible controls matching search criteria.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.desktop_vision import (
    UIAControlType,
    WindowInfo,
    DesktopHierarchy,
    AccessibleControl,
    ControlSearchQuery,
)
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver


# ---------------- 1. GET ACTIVE DESKTOP WINDOW ----------------

class GetActiveDesktopWindowArgs(BaseModel):
    pass


def preview_get_active_desktop_window(args: Dict[str, Any]) -> str:
    return "[Tier 0] Inspect Active Window: Query foreground desktop application metadata"


@registry.register(
    name="get_active_desktop_window",
    tier=0,
    description="Retrieve metadata for the current foreground active window (title, process, bounds, HWND)",
    args_schema=GetActiveDesktopWindowArgs,
    preview_fn=preview_get_active_desktop_window,
)
async def get_active_desktop_window() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    window = WindowsUIAResolver.get_active_window()
    if not window:
        return {"status": "none", "active_window": None}

    return {
        "status": "success",
        "active_window": window.model_dump(),
    }


# ---------------- 2. LIST DESKTOP WINDOWS ----------------

class ListDesktopWindowsArgs(BaseModel):
    include_hidden: bool = Field(default=False, description="Whether to include hidden or background system windows")


def preview_list_desktop_windows(args: Dict[str, Any]) -> str:
    hidden = " (including hidden)" if args.get("include_hidden", False) else ""
    return f"[Tier 0] List Windows: Enumerate top-level open application windows{hidden}"


@registry.register(
    name="list_desktop_windows",
    tier=0,
    description="Enumerate top-level open desktop application windows with titles, processes, and bounding boxes",
    args_schema=ListDesktopWindowsArgs,
    preview_fn=preview_list_desktop_windows,
)
async def list_desktop_windows(include_hidden: bool = False) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    windows = WindowsUIAResolver.list_open_windows(include_hidden=include_hidden)
    return {
        "status": "success",
        "count": len(windows),
        "windows": [w.model_dump() for w in windows],
    }


# ---------------- 3. INSPECT WINDOW UIA CONTROLS ----------------

class InspectWindowUIAControlsArgs(BaseModel):
    hwnd: Optional[int] = Field(default=None, description="Window handle (HWND). If omitted, inspects the active window.")
    max_depth: int = Field(default=5, ge=1, le=15, description="Maximum tree traversal depth")
    max_controls: int = Field(default=200, ge=1, le=1000, description="Maximum number of controls to return")


def preview_inspect_window_uia_controls(args: Dict[str, Any]) -> str:
    hwnd = args.get("hwnd")
    target = f"HWND {hwnd}" if hwnd else "active window"
    depth = args.get("max_depth", 5)
    return f"[Tier 0] Inspect UIA Controls: Walk accessibility tree for {target} (depth={depth})"


@registry.register(
    name="inspect_window_uia_controls",
    tier=0,
    description="Traverse native Windows UI Automation control hierarchy for a window, extracting controls, roles, and bounds",
    args_schema=InspectWindowUIAControlsArgs,
    preview_fn=preview_inspect_window_uia_controls,
)
async def inspect_window_uia_controls(
    hwnd: Optional[int] = None,
    max_depth: int = 5,
    max_controls: int = 200,
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    hierarchy = WindowsUIAResolver.walk_control_tree(
        hwnd=hwnd,
        max_depth=max_depth,
        max_controls=max_controls,
    )
    return {
        "status": "success",
        "hierarchy": hierarchy.model_dump(),
    }


# ---------------- 4. FIND DESKTOP CONTROL ----------------

class FindDesktopControlArgs(BaseModel):
    hwnd: Optional[int] = Field(default=None, description="Optional window HWND to restrict search")
    name: Optional[str] = Field(default=None, description="Control name or text label (case-insensitive substring)")
    control_type: Optional[str] = Field(default=None, description="UIA control type (e.g. 'Button', 'Edit', 'ComboBox')")
    automation_id: Optional[str] = Field(default=None, description="Exact or substring AutomationId")
    class_name: Optional[str] = Field(default=None, description="Control ClassName")
    max_results: int = Field(default=10, ge=1, le=100, description="Maximum number of matches")


def preview_find_desktop_control(args: Dict[str, Any]) -> str:
    name = args.get("name") or "*"
    ctype = args.get("control_type") or "any"
    return f"[Tier 0] Find Desktop Control: Search controls matching name='{name}', type='{ctype}'"


@registry.register(
    name="find_desktop_control",
    tier=0,
    description="Locate accessible controls matching query parameters across a window or active desktop",
    args_schema=FindDesktopControlArgs,
    preview_fn=preview_find_desktop_control,
)
async def find_desktop_control(
    hwnd: Optional[int] = None,
    name: Optional[str] = None,
    control_type: Optional[str] = None,
    automation_id: Optional[str] = None,
    class_name: Optional[str] = None,
    max_results: int = 10,
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    query = ControlSearchQuery(
        name=name,
        control_type=control_type,
        automation_id=automation_id,
        class_name=class_name,
        max_results=max_results,
    )

    matches = WindowsUIAResolver.find_control(query=query, hwnd=hwnd)
    return {
        "status": "success",
        "match_count": len(matches),
        "matches": [m.model_dump() for m in matches],
    }
