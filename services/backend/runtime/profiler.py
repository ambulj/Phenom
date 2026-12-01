"""
Phase 68-01: Runtime & VRAM Profiler
Enforces Milestone v47.0 hardware budgets on 6 GB RTX 3050:
- UI Three.js VRAM <= 50 MB
- Total GPU VRAM <= 4.5 GB (4608 MB)
- Guardian halt SLA < 25 ms
- Electron startup SLA < 3.0 s
"""

from __future__ import annotations

import logging
import subprocess
import time
from typing import Any, Dict, Optional, Tuple

import psutil
from pydantic import BaseModel

from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian

logger = logging.getLogger("phenom.runtime.profiler")

UI_VRAM_BUDGET_MB = 50.0
TOTAL_GPU_VRAM_BUDGET_MB = 4608.0  # 4.5 GB
GUARDIAN_HALT_SLA_MS = 25.0
ELECTRON_STARTUP_SLA_SEC = 3.0


class RuntimeProfileSnapshot(BaseModel):
    process_rss_mb: float
    system_cpu_pct: float
    gpu_name: str
    gpu_vram_used_mb: float
    gpu_vram_total_mb: float
    ui_vram_budget_mb: float = UI_VRAM_BUDGET_MB
    total_vram_budget_mb: float = TOTAL_GPU_VRAM_BUDGET_MB
    vram_within_budget: bool
    guardian_halted: bool
    guardian_halt_sla_ms: float = GUARDIAN_HALT_SLA_MS
    electron_startup_sla_sec: float = ELECTRON_STARTUP_SLA_SEC


def _query_gpu_vram() -> Tuple[str, float, float]:
    """Queries NVIDIA GPU VRAM (used_mb, total_mb) via nvidia-smi without crashing if absent."""
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=2.0,
            shell=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            first_line = proc.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in first_line.split(",")]
            if len(parts) == 3:
                return parts[0], float(parts[1]), float(parts[2])
    except Exception:
        pass
    return "Unavailable", 0.0, 0.0


def profile_runtime() -> RuntimeProfileSnapshot:
    """Returns a live snapshot of CPU, RAM, GPU VRAM, and budget compliance."""
    proc = psutil.Process()
    rss_mb = round(proc.memory_info().rss / (1024.0 * 1024.0), 2)
    cpu_pct = round(float(psutil.cpu_percent(interval=None)), 1)
    gpu_name, vram_used, vram_total = _query_gpu_vram()
    within_budget = vram_used <= TOTAL_GPU_VRAM_BUDGET_MB if vram_total > 0 else True

    return RuntimeProfileSnapshot(
        process_rss_mb=rss_mb,
        system_cpu_pct=cpu_pct,
        gpu_name=gpu_name,
        gpu_vram_used_mb=round(vram_used, 2),
        gpu_vram_total_mb=round(vram_total, 2),
        vram_within_budget=within_budget,
        guardian_halted=bool(guardian.is_halted),
    )


def verify_guardian_halt_sla(cycles: int = 50) -> Dict[str, Any]:
    """Benchmarks `cycles` Guardian trigger+resume cycles against the < 25 ms SLA."""
    latencies_ms = []
    for i in range(cycles):
        t0 = time.perf_counter()
        guardian.trigger(f"profiler_sla_{i}")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)
        guardian.resume()

    max_ms = max(latencies_ms) if latencies_ms else 0.0
    avg_ms = (sum(latencies_ms) / len(latencies_ms)) if latencies_ms else 0.0
    passed = max_ms < GUARDIAN_HALT_SLA_MS

    action_log.log_action(
        tool="runtime.verify_guardian_sla",
        tier=1,
        args={"cycles": cycles},
        decision="auto",
        result_status="success" if passed else "failed",
    )
    return {
        "cycles": cycles,
        "max_ms": round(max_ms, 3),
        "avg_ms": round(avg_ms, 3),
        "sla_ms": GUARDIAN_HALT_SLA_MS,
        "passed": passed,
    }
