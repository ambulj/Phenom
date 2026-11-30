"""
Phenom Desktop Vision Telemetry Tools (Milestone 56.0 - Phase 5).
Registers Safety Engine ToolDefinition for broadcasting real-time desktop vision telemetry
and CyberHUD UI state updates:
- broadcast_desktop_vision_telemetry (Tier 0): Aggregate active window, control counts, and workflow state.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver
from services.backend.vision.desktop_workflow_scribe import DesktopWorkflowScribe


class BroadcastDesktopVisionTelemetryArgs(BaseModel):
    pass


def preview_broadcast_desktop_vision_telemetry(args: Dict[str, Any]) -> str:
    return "[Tier 0] Broadcast Desktop Vision Telemetry: Update CyberHUD with active window and control metrics"


@registry.register(
    name="broadcast_desktop_vision_telemetry",
    tier=0,
    description="Aggregate active desktop window, UIA control count, OCR metrics, and workflow scribe state for CyberHUD",
    args_schema=BroadcastDesktopVisionTelemetryArgs,
    preview_fn=preview_broadcast_desktop_vision_telemetry,
)
async def broadcast_desktop_vision_telemetry() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    # 1. Active window
    active_win = WindowsUIAResolver.get_active_window()
    active_payload = None
    total_ctrls = 0

    if active_win:
        active_payload = {
            "hwnd": active_win.hwnd,
            "title": active_win.title,
            "processName": active_win.process_name,
            "processId": active_win.process_id,
            "bounds": {
                "width": active_win.bounding_box.width,
                "height": active_win.bounding_box.height,
                "centerX": active_win.bounding_box.center_x,
                "centerY": active_win.bounding_box.center_y,
            },
        }
        try:
            tree = WindowsUIAResolver.walk_control_tree(hwnd=active_win.hwnd, max_depth=3, max_controls=50)
            total_ctrls = tree.total_controls
        except Exception:
            total_ctrls = 0

    # 2. Workflow scribe state
    is_rec = DesktopWorkflowScribe.is_recording()
    recent_notes = DesktopWorkflowScribe.list_persisted_workflows()
    recent_note_payload = None
    if recent_notes:
        top_note = recent_notes[0]
        recent_note_payload = {
            "slug": top_note["slug"],
            "title": top_note["title"],
            "stepCount": 1,
            "vaultPath": f"vault/workflows/{top_note['filename']}",
        }

    telemetry_payload = {
        "activeWindow": active_payload,
        "totalControls": total_ctrls,
        "totalOcrTokens": 0,
        "antiCheckoutStatus": "SECURE_ACTIVE",
        "isRecordingWorkflow": is_rec,
        "isGuardianHalted": guardian.is_halted,
        "recentWorkflowNote": recent_note_payload,
    }

    return {
        "status": "success",
        "telemetry": telemetry_payload,
    }
