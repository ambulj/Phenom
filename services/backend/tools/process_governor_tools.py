"""
Phenom Process Governor Tools (Milestone 59.0 - Phase 3).
Registers Safety Engine ToolDefinitions for process termination:
- terminate_desktop_process (Tier 1): Safely terminate runaway or hung desktop applications with confirmation.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.system_sentinel import (
    ProcessTerminateRequest,
    ProcessTerminateResult,
)
from services.backend.sentinel.process_governor import ProcessGovernor, SafetyViolationError


class TerminateDesktopProcessArgs(BaseModel):
    pid: int = Field(description="Target process ID to terminate")
    process_name: Optional[str] = Field(default=None, description="Expected process name for verification")
    force_kill: bool = Field(default=False, description="Whether to bypass graceful WM_CLOSE and force kill")
    reason: str = Field(default="Process governance termination", description="Rationale for terminating application")


def preview_terminate_desktop_process(args: Dict[str, Any]) -> str:
    pid = args.get("pid")
    pname = args.get("process_name") or "unknown process"
    force = args.get("force_kill", False)
    mode = "FORCE KILL" if force else "Graceful Close (WM_CLOSE)"
    return (
        f"[Tier 1] Terminate Desktop Application: Close '{pname}' (PID: {pid}) via {mode}. "
        "Unsaved work in this application may be lost."
    )


@registry.register(
    name="terminate_desktop_process",
    tier=1,
    description="Safely terminate an unresponsive, runaway, or user-selected desktop application process (Tier 1 confirmation required)",
    args_schema=TerminateDesktopProcessArgs,
    preview_fn=preview_terminate_desktop_process,
)
async def terminate_desktop_process(
    pid: int,
    process_name: Optional[str] = None,
    force_kill: bool = False,
    reason: str = "Process governance termination",
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    request = ProcessTerminateRequest(
        pid=pid,
        process_name=process_name,
        force_kill=force_kill,
        reason=reason,
    )

    result = ProcessGovernor.terminate_process(request)
    return {
        "status": "success" if result.success else "failed",
        "result": result.model_dump(),
    }
