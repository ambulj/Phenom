"""
Phenom Safe Desktop Action Tools (Milestone 56.0 - Phase 3).
Registers Safety Engine ToolDefinitions for shielded native desktop interaction:
- execute_safe_desktop_click (Tier 1): Click accessible control or screen coordinate with Rule 8 barrier.
- execute_safe_desktop_type (Tier 1): Type text into focused control with credential protection.
- focus_desktop_window (Tier 0): Bring target window to foreground.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.vision.safe_desktop_actor import SafeDesktopActor, SafetyViolationError
from services.backend.schemas.desktop_vision import (
    DesktopActionType,
    AccessibleControl,
    UIABoundingBox,
    UIAControlType,
)


# ---------------- 1. EXECUTE SAFE DESKTOP CLICK ----------------

class ExecuteSafeDesktopClickArgs(BaseModel):
    x: Optional[int] = Field(default=None, description="Screen X coordinate to click")
    y: Optional[int] = Field(default=None, description="Screen Y coordinate to click")
    target_name: Optional[str] = Field(default="", description="Button label or target description for safety barrier validation")
    hwnd: Optional[int] = Field(default=None, description="Target window handle")
    reason: str = Field(default="Desktop navigation", description="Operator rationale for this click")


def preview_execute_safe_desktop_click(args: Dict[str, Any]) -> str:
    target = args.get("target_name") or "coordinates"
    x = args.get("x")
    y = args.get("y")
    coord_str = f" at ({x}, {y})" if x is not None and y is not None else ""
    return f"[Tier 1] Desktop Click: Click '{target}'{coord_str} with Rule 8 Shield"


@registry.register(
    name="execute_safe_desktop_click",
    tier=1,
    description="Safely click a desktop UI element or screen coordinates after pre-action Rule 8 checkout barrier validation",
    args_schema=ExecuteSafeDesktopClickArgs,
    preview_fn=preview_execute_safe_desktop_click,
)
async def execute_safe_desktop_click(
    x: Optional[int] = None,
    y: Optional[int] = None,
    target_name: Optional[str] = "",
    hwnd: Optional[int] = None,
    reason: str = "Desktop navigation",
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    cx = x if x is not None else 0
    cy = y if y is not None else 0

    result = SafeDesktopActor.click_at(
        x=cx,
        y=cy,
        label_hint=target_name or "",
        hwnd=hwnd,
        reason=reason,
    )

    return {
        "status": "success" if result.success else "failed",
        "result": result.model_dump(),
    }


# ---------------- 2. EXECUTE SAFE DESKTOP TYPE ----------------

class ExecuteSafeDesktopTypeArgs(BaseModel):
    text: str = Field(min_length=1, description="Text string to type")
    target_name: Optional[str] = Field(default="", description="Target field label for credential barrier check")
    hwnd: Optional[int] = Field(default=None, description="Target window handle")
    reason: str = Field(default="Form entry", description="Operator rationale for typing")


def preview_execute_safe_desktop_type(args: Dict[str, Any]) -> str:
    count = len(args.get("text", ""))
    target = args.get("target_name") or "focused control"
    return f"[Tier 1] Desktop Type: Type {count} characters into '{target}' [Credential Protection Active]"


@registry.register(
    name="execute_safe_desktop_type",
    tier=1,
    description="Type text into a focused desktop control after validating that target is not a password or credential field",
    args_schema=ExecuteSafeDesktopTypeArgs,
    preview_fn=preview_execute_safe_desktop_type,
)
async def execute_safe_desktop_type(
    text: str,
    target_name: Optional[str] = "",
    hwnd: Optional[int] = None,
    reason: str = "Form entry",
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    mock_ctrl = None
    if target_name:
        mock_ctrl = AccessibleControl(
            control_id="type_target",
            name=target_name,
            automation_id=target_name,
            class_name="Edit",
            control_type=UIAControlType.EDIT,
            bounding_box=UIABoundingBox(),
        )

    result = SafeDesktopActor.type_text(
        text=text,
        target_control=mock_ctrl,
        hwnd=hwnd,
        reason=reason,
    )

    return {
        "status": "success" if result.success else "failed",
        "result": result.model_dump(),
    }


# ---------------- 3. FOCUS DESKTOP WINDOW ----------------

class FocusDesktopWindowArgs(BaseModel):
    hwnd: int = Field(gt=0, description="Window handle (HWND) to bring to the foreground")


def preview_focus_desktop_window(args: Dict[str, Any]) -> str:
    hwnd = args.get("hwnd", 0)
    return f"[Tier 0] Focus Window: Bring application window HWND {hwnd} to foreground"


@registry.register(
    name="focus_desktop_window",
    tier=0,
    description="Bring a target desktop application window to foreground without input mutation",
    args_schema=FocusDesktopWindowArgs,
    preview_fn=preview_focus_desktop_window,
)
async def focus_desktop_window(hwnd: int) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    result = SafeDesktopActor.focus_window(hwnd=hwnd)
    return {
        "status": "success" if result.success else "failed",
        "result": result.model_dump(),
    }
