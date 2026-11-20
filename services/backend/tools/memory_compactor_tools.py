"""
Phenom Memory Compactor Tools (Milestone 59.0 - Phase 4).
Registers Safety Engine ToolDefinitions for working set memory optimization:
- optimize_system_memory (Tier 1): Trim working sets and garbage collect RAM with confirmation.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
import psutil

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.system_sentinel import (
    MemoryCompactionRequest,
    MemoryCompactionResult,
)
from services.backend.sentinel.memory_compactor import MemoryCompactor


class OptimizeSystemMemoryArgs(BaseModel):
    target_pids: Optional[List[int]] = Field(default=None, description="Optional specific process IDs to compact")
    reason: str = Field(default="Pre-inference working set optimization", description="Rationale for memory compaction")


def preview_optimize_system_memory(args: Dict[str, Any]) -> str:
    target_pids = args.get("target_pids")
    vm = psutil.virtual_memory()
    free_gb = round(vm.available / (1024.0 ** 3), 2)
    targets_str = f"{len(target_pids)} specified processes" if target_pids else "top user-mode applications"
    return (
        f"[Tier 1] Optimize System Memory: Trim working sets across {targets_str} and invoke garbage collection. "
        f"Current available RAM: {free_gb} GB."
    )


@registry.register(
    name="optimize_system_memory",
    tier=1,
    description="Trim process working sets and trigger Python garbage collection to reclaim physical host RAM (Tier 1 confirmation required)",
    args_schema=OptimizeSystemMemoryArgs,
    preview_fn=preview_optimize_system_memory,
)
async def optimize_system_memory(
    target_pids: Optional[List[int]] = None,
    reason: str = "Pre-inference working set optimization",
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    request = MemoryCompactionRequest(
        target_pids=target_pids,
        reason=reason,
    )

    result = MemoryCompactor.compact_memory(request)
    return {
        "status": "success" if result.success else "failed",
        "result": result.model_dump(),
    }
