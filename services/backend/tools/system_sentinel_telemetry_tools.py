"""
Phenom System Sentinel Telemetry Tools (Milestone 59.0 - Phase 5).
Registers Safety Engine ToolDefinitions for broadcasting unified hardware & diagnostic sentinel telemetry:
- broadcast_system_sentinel_telemetry (Tier 0): Aggregate hardware metrics, GPU VRAM, process rankings, and hung windows for CyberHUD.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.sentinel.hardware_telemetry_monitor import HardwareTelemetryMonitor
from services.backend.sentinel.process_tree_inspector import ProcessTreeInspector


class BroadcastSystemSentinelTelemetryArgs(BaseModel):
    ranking_limit: int = Field(default=5, ge=1, le=20, description="Number of top processes to include")


def preview_broadcast_system_sentinel_telemetry(args: Dict[str, Any]) -> str:
    limit = args.get("ranking_limit", 5)
    return f"[Tier 0] Broadcast System Sentinel Telemetry: Stream CPU, RAM, GPU VRAM, and top {limit} processes to CyberHUD"


@registry.register(
    name="broadcast_system_sentinel_telemetry",
    tier=0,
    description="Aggregate real-time host hardware metrics, NVIDIA RTX 3050 VRAM status, process trees, and hung window alerts for CyberHUD",
    args_schema=BroadcastSystemSentinelTelemetryArgs,
    preview_fn=preview_broadcast_system_sentinel_telemetry,
)
async def broadcast_system_sentinel_telemetry(ranking_limit: int = 5) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    hw_telemetry = HardwareTelemetryMonitor.get_telemetry_snapshot()
    process_snapshot = ProcessTreeInspector.inspect_process_tree(limit=ranking_limit)

    payload = {
        "hardware": hw_telemetry.model_dump(),
        "process_tree": process_snapshot.model_dump(),
        "sentinel_status": "ONLINE" if not guardian.is_halted else "HALTED",
    }

    return {
        "status": "success",
        "result": payload,
    }
