"""
Phenom Context Interop Telemetry Tools (Milestone 57.0 - Phase 5).
Registers Safety Engine ToolDefinition for broadcasting real-time context fusion and clipboard telemetry:
- broadcast_context_interop_telemetry (Tier 0): Aggregate active multi-app context, clipboard stream, and Guardian state.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.interop.multi_app_context_harvester import MultiAppContextHarvester
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager


class BroadcastContextInteropTelemetryArgs(BaseModel):
    pass


def preview_broadcast_context_interop_telemetry(args: Dict[str, Any]) -> str:
    return "[Tier 0] Broadcast Context Interop Telemetry: Update CyberHUD with active multi-app context and clipboard stream"


@registry.register(
    name="broadcast_context_interop_telemetry",
    tier=0,
    description="Aggregate active multi-app context snapshot and latest encrypted clipboard item for CyberHUD",
    args_schema=BroadcastContextInteropTelemetryArgs,
    preview_fn=preview_broadcast_context_interop_telemetry,
)
async def broadcast_context_interop_telemetry() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    import time

    # 1. Harvest multi-app context
    t0 = time.perf_counter()
    snapshot = MultiAppContextHarvester.harvest_context()
    harvest_latency_ms = (time.perf_counter() - t0) * 1000.0

    # 2. Get latest clipboard snippet
    latest_clip = ClipboardHistoryManager.get_instance().get_latest_item()
    clip_payload = None
    if latest_clip:
        clip_payload = {
            "id": latest_clip.item_id,
            "text": latest_clip.content,
            "contentType": latest_clip.content_type.value,
            "isRedacted": latest_clip.is_redacted,
            "timestamp": latest_clip.timestamp_iso,
        }

    telemetry_payload = {
        "activeWindow": {
            "hwnd": snapshot.active_hwnd,
            "title": snapshot.active_window_title,
            "processName": snapshot.active_process_name,
            "processId": 0,
        } if snapshot.active_hwnd else None,
        "browserContext": {
            "url": snapshot.browser_url,
            "title": snapshot.browser_title,
        } if (snapshot.browser_url or snapshot.browser_title) else None,
        "editorContext": {
            "filePath": snapshot.editor_file_path,
            "fileName": snapshot.editor_file_path.split("/")[-1].split("\\")[-1] if snapshot.editor_file_path else None,
            "editorName": None,
        } if snapshot.editor_file_path else None,
        "latestClipboard": clip_payload,
        "harvestLatencyMs": round(harvest_latency_ms, 2),
        "isGuardianHalted": guardian.is_halted,
    }

    return {
        "status": "success",
        "telemetry": telemetry_payload,
    }
