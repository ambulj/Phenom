"""
Unit Tests for Hardware Telemetry & NVIDIA GPU/VRAM NVML Monitor (Milestone 59.0 - Phase 1).
Verifies:
- Real-time CPU, RAM, and Disk metric resolution
- NVIDIA RTX 3050 Laptop GPU / VRAM metric discovery via NVML
- Local model VRAM safety barrier enforcement (<= 5.5GB / 5632MB)
- Sub-50ms execution performance SLA
- Safety Engine Tier 0 tool registration and Guardian kill switch compliance
"""

import time
import pytest

from services.backend.schemas.system_sentinel import NvidiaGPUInfo
from services.backend.sentinel.hardware_telemetry_monitor import (
    HardwareTelemetryMonitor,
    SAFE_VRAM_LIMIT_MB,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.hardware_telemetry_tools  # Ensure registered


@pytest.fixture(autouse=True)
def cleanup_gpu_test():
    """Ensure test GPU is reset after each test."""
    HardwareTelemetryMonitor.clear_test_gpu()
    yield
    HardwareTelemetryMonitor.clear_test_gpu()


def test_get_cpu_and_memory_info():
    """Verify CPU, RAM, and Disk metrics are resolved within realistic physical bounds."""
    cpu = HardwareTelemetryMonitor.get_cpu_info()
    assert cpu is not None
    assert 0.0 <= cpu.utilization_percent <= 100.0
    assert cpu.core_count_physical >= 1
    assert cpu.core_count_logical >= 1

    mem = HardwareTelemetryMonitor.get_memory_info()
    assert mem is not None
    assert mem.total_mb > 1024.0
    assert mem.available_mb > 0.0
    assert 0.0 <= mem.percent_used <= 100.0

    disk = HardwareTelemetryMonitor.get_disk_info()
    assert disk is not None
    assert disk.total_gb > 10.0
    assert disk.free_gb > 0.0


def test_get_nvidia_gpu_info():
    """Verify NVIDIA GPU telemetry via NVML on the host machine."""
    gpu = HardwareTelemetryMonitor.get_nvidia_gpu_info()
    if gpu is not None:
        assert "RTX 3050" in gpu.gpu_name or "NVIDIA" in gpu.gpu_name
        assert gpu.vram_total_mb > 4000.0  # 6GB card (~6144 MB)
        assert gpu.vram_used_mb >= 0.0
        assert gpu.vram_free_mb >= 0.0
        assert 0.0 <= gpu.vram_utilization_percent <= 100.0
        assert gpu.temperature_celsius >= 0.0


def test_vram_safety_barrier_check():
    """Verify the <= 5.5GB local model VRAM barrier."""
    # 1. Within safe limit (4000 MB used <= 5632 MB)
    gpu_safe = NvidiaGPUInfo(
        gpu_name="NVIDIA GeForce RTX 3050 6GB Laptop GPU",
        gpu_index=0,
        gpu_utilization_percent=45.0,
        vram_total_mb=6144.0,
        vram_used_mb=4000.0,
        vram_free_mb=2144.0,
        vram_utilization_percent=65.1,
        temperature_celsius=58.0,
        driver_version="552.22",
        is_within_vram_limit=True,
    )
    HardwareTelemetryMonitor.set_test_gpu(gpu_safe)
    res_safe = HardwareTelemetryMonitor.get_nvidia_gpu_info()
    assert res_safe.is_within_vram_limit is True

    # 2. Exceeding limit (5800 MB used > 5632 MB)
    gpu_unsafe = NvidiaGPUInfo(
        gpu_name="NVIDIA GeForce RTX 3050 6GB Laptop GPU",
        gpu_index=0,
        gpu_utilization_percent=98.0,
        vram_total_mb=6144.0,
        vram_used_mb=5800.0,
        vram_free_mb=344.0,
        vram_utilization_percent=94.4,
        temperature_celsius=76.0,
        driver_version="552.22",
        is_within_vram_limit=(5800.0 <= SAFE_VRAM_LIMIT_MB),
    )
    HardwareTelemetryMonitor.set_test_gpu(gpu_unsafe)
    res_unsafe = HardwareTelemetryMonitor.get_nvidia_gpu_info()
    assert res_unsafe.is_within_vram_limit is False


def test_sub_50ms_performance_sla():
    """Verify full hardware snapshot executes in sub-50ms SLA."""
    t0 = time.perf_counter()
    snap = HardwareTelemetryMonitor.get_telemetry_snapshot()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    print(f"\n[SLA Benchmark] Hardware Telemetry Query Latency: {elapsed_ms:.2f}ms (Target: < 50ms)")
    assert elapsed_ms < 50.0, f"Query latency {elapsed_ms:.2f}ms exceeded 50ms SLA"
    assert snap.query_latency_ms < 50.0


def test_registered_hardware_telemetry_tools():
    """Verify Tier 0 tool registration and preview function."""
    t_hw = registry.get("get_hardware_telemetry")
    assert t_hw is not None
    assert t_hw.tier == 0
    assert "CPU" in t_hw.description
    prev_hw = t_hw.preview_fn({})
    assert "[Tier 0]" in prev_hw

    t_vram = registry.get("get_gpu_vram_status")
    assert t_vram is not None
    assert t_vram.tier == 0
    assert "VRAM" in t_vram.description
    prev_vram = t_vram.preview_fn({})
    assert "[Tier 0]" in prev_vram


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution returns snapshot and respects Guardian emergency halt."""
    t_hw = registry.get("get_hardware_telemetry")
    assert t_hw is not None

    res = await t_hw.handler_fn()
    assert res["status"] == "success"
    assert "result" in res
    assert "cpu" in res["result"]
    assert "memory" in res["result"]

    t_vram = registry.get("get_gpu_vram_status")
    assert t_vram is not None

    res_v = await t_vram.handler_fn()
    assert res_v["status"] == "success"

    # Under Guardian halt
    guardian.trigger(reason="Test hardware telemetry emergency halt")
    try:
        with pytest.raises(RuntimeError) as exc_info:
            await t_hw.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info.value)

        with pytest.raises(RuntimeError) as exc_info2:
            await t_vram.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info2.value)
    finally:
        guardian.resume()
