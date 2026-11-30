"""
Phenom Cross-App Data Pipe Tools (Milestone 57.0 - Phase 4).
Registers Safety Engine ToolDefinitions for safe data injection across desktop apps:
- pipe_data_to_application (Tier 1): Route text into target application window with Rule 8 barrier.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.context_interop import (
    DataPipeRequest,
    DataPipeResult,
)
from services.backend.interop.cross_app_data_pipe import CrossAppDataPipe


# ---------------- 1. PIPE DATA TO APPLICATION ----------------

class PipeDataToApplicationArgs(BaseModel):
    data: str = Field(min_length=1, description="Data string or formatted text to inject into target window")
    target_hwnd: Optional[int] = Field(default=None, description="Optional target window handle (HWND)")
    target_process: Optional[str] = Field(default=None, description="Optional target process name (e.g. 'code.exe', 'notepad.exe')")
    restore_clipboard: bool = Field(default=True, description="Whether to restore user's original clipboard after injection")
    reason: str = Field(default="Cross-application data pipe", description="Operator rationale for data injection")


def preview_pipe_data_to_application(args: Dict[str, Any]) -> str:
    count = len(args.get("data", ""))
    target = args.get("target_process") or (f"HWND {args.get('target_hwnd')}" if args.get("target_hwnd") else "active window")
    return f"[Tier 1] Pipe Data to App: Inject {count} characters into '{target}' [Rule 8 Shield Active]"


@registry.register(
    name="pipe_data_to_application",
    tier=1,
    description="Safely inject text or structured data into target desktop application with Rule 8 anti-checkout barrier and clipboard preservation",
    args_schema=PipeDataToApplicationArgs,
    preview_fn=preview_pipe_data_to_application,
)
async def pipe_data_to_application(
    data: str,
    target_hwnd: Optional[int] = None,
    target_process: Optional[str] = None,
    restore_clipboard: bool = True,
    reason: str = "Cross-application data pipe",
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    req = DataPipeRequest(
        data_to_pipe=data,
        target_hwnd=target_hwnd,
        target_process=target_process,
        restore_clipboard=restore_clipboard,
        reason=reason,
    )
    result = CrossAppDataPipe.pipe_data(req)

    return {
        "status": "success" if result.success else "failed",
        "result": result.model_dump(),
    }
