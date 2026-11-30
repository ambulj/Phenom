"""
Phenom Hardware Telemetry Tools (Milestone 59.0 - Phase 1).
Registers Safety Engine ToolDefinitions for inspecting host hardware and NVIDIA GPU metrics:
- get_hardware_telemetry (Tier 0): Query CPU, RAM, Disk, and GPU snapshot in sub-50ms SLA.
- get_gpu_vram_status (Tier 0): Query NVIDIA RTX 3050 Laptop GPU VRAM allocation and temperature.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.sentinel.hardware_telemetry_monitor import HardwareTelemetryMonitor


class GetHardwareTelemetryArgs(BaseModel):
    pass


def preview_get_hardware_telemetry(args: Dict[str, Any]) -> str:
    return "[Tier 0] Get Hardware Telemetry: Query host CPU, RAM, Disk, and GPU metrics"


@registry.register(
    name="get_hardware_telemetry",
    tier=0,
    description="Query real-time host CPU utilization, RAM capacity, disk usage, and NVIDIA GPU telemetry",
    args_schema=GetHardwareTelemetryArgs,
    preview_fn=preview_get_hardware_telemetry,
)
async def get_hardware_telemetry() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    snapshot = HardwareTelemetryMonitor.get_telemetry_snapshot()
    return {
        "status": "success",
        "result": snapshot.model_dump(),
    }


class GetGpuVramStatusArgs(BaseModel):
    pass


def preview_get_gpu_vram_status(args: Dict[str, Any]) -> str:
    return "[Tier 0] Get GPU VRAM Status: Query NVIDIA RTX 3050 VRAM allocation and local model safety limit"


@registry.register(
    name="get_gpu_vram_status",
    tier=0,
    description="Inspect NVIDIA GPU VRAM allocation, utilization %, temperature, and verify <= 5.5GB local model limit",
    args_schema=GetGpuVramStatusArgs,
    preview_fn=preview_get_gpu_vram_status,
)
async def get_gpu_vram_status() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    gpu_info = HardwareTelemetryMonitor.get_nvidia_gpu_info()
    return {
        "status": "success",
        "result": gpu_info.model_dump() if gpu_info else None,
    }
