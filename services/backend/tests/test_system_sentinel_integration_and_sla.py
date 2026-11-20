"""
System Sentinel Integration & 100-Cycle Guardian SLA Benchmark (Phase 59-05).
Verifies:
- Complete E2E Sentinel diagnostic pipeline:
  1. Hardware Telemetry & NVIDIA GPU/VRAM NVML evaluation (SENTINEL-01)
  2. Process Tree Inspector & Hung Window Detection (SENTINEL-02)
  3. Sovereign Process Governor Protection Barrier (SENTINEL-03)
  4. Working Set Compactor & RAM Optimization (SENTINEL-04)
  5. Unified CyberHUD Telemetry Streaming (SENTINEL-05)
- 100-cycle Guardian kill switch emergency halt benchmark (< 25.0ms SLA across all 7 tools).
"""

import os
import time
import statistics
import pytest

from services.backend.sentinel.hardware_telemetry_monitor import HardwareTelemetryMonitor
from services.backend.sentinel.process_tree_inspector import (
    ProcessTreeInspector,
    PROTECTED_PROCESS_NAMES,
)
from services.backend.sentinel.process_governor import (
    ProcessGovernor,
    SafetyViolationError,
)
from services.backend.sentinel.memory_compactor import MemoryCompactor
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.system_sentinel import (
    ProcessTerminateRequest,
    MemoryCompactionRequest,
)
import services.backend.tools.hardware_telemetry_tools
import services.backend.tools.process_inspector_tools
import services.backend.tools.process_governor_tools
import services.backend.tools.memory_compactor_tools
import services.backend.tools.system_sentinel_telemetry_tools
from services.backend.tools.system_sentinel_telemetry_tools import broadcast_system_sentinel_telemetry


@pytest.fixture(autouse=True)
def reset_guardian_fixture():
    if guardian.is_halted:
        guardian.resume()
    yield
    if guardian.is_halted:
        guardian.resume()


@pytest.mark.asyncio
async def test_system_sentinel_e2e_pipeline():
    """Verify full end-to-end telemetry, inspection, governance, compaction, and broadcasting."""
    # Step 1: Hardware Telemetry & GPU evaluation
    hw = HardwareTelemetryMonitor.get_telemetry_snapshot()
    assert hw.cpu.core_count_physical >= 1
    assert hw.memory.total_mb > 0.0
    if hw.gpu:
        assert isinstance(hw.gpu.is_within_vram_limit, bool)
        assert hw.gpu.vram_total_mb > 0.0

    # Step 2: Process Tree Inspection & Protected Tagging
    snapshot = ProcessTreeInspector.inspect_process_tree(limit=10)
    assert snapshot.total_process_count > 0
    assert len(snapshot.top_cpu_processes) > 0
    assert len(snapshot.top_memory_processes) > 0

    # Ensure critical system processes are tagged protected
    for proc in snapshot.top_memory_processes:
        if proc.name.lower() in PROTECTED_PROCESS_NAMES:
            assert proc.is_protected is True

    # Step 3: Unresponsive Window Probing
    hung_wins = ProcessTreeInspector.detect_hung_windows()
    assert isinstance(hung_wins, list)

    # Step 4: Governance Barrier Hard-Block (Rule 10)
    with pytest.raises(SafetyViolationError) as exc_violation:
        ProcessGovernor.terminate_process(
            ProcessTerminateRequest(pid=4, process_name="System", reason="E2E test attack")
        )
    assert "Rule 10" in str(exc_violation.value)

    # Step 5: Working Set Memory Compaction
    compaction_res = MemoryCompactor.compact_memory(
        MemoryCompactionRequest(target_pids=[os.getpid()], reason="E2E compaction test")
    )
    assert compaction_res.success is True
    assert compaction_res.compacted_processes_count >= 1

    # Step 6: Unified Telemetry Broadcast for CyberHUD
    broadcast_res = await broadcast_system_sentinel_telemetry(ranking_limit=5)
    assert broadcast_res["status"] == "success"
    assert "hardware" in broadcast_res["result"]
    assert "process_tree" in broadcast_res["result"]
    assert broadcast_res["result"]["sentinel_status"] == "ONLINE"


@pytest.mark.asyncio
async def test_100_cycle_guardian_emergency_halt_sla():
    """
    Benchmark 100 consecutive Guardian kill switch emergency halts across all 7 sentinel tools.
    Verifies deterministic sub-25ms SLA (target < 1.0ms).
    """
    tools_to_test = [
        "get_hardware_telemetry",
        "get_gpu_vram_status",
        "inspect_process_tree",
        "detect_hung_desktop_windows",
        "terminate_desktop_process",
        "optimize_system_memory",
        "broadcast_system_sentinel_telemetry",
    ]

    # Warmup cycle to fault-in any pages trimmed during prior memory compaction tests
    guardian.trigger(reason="Warmup")
    try:
        for tool_name in tools_to_test:
            tool_def = registry.get(tool_name)
            if tool_def:
                try:
                    if tool_name == "terminate_desktop_process":
                        await tool_def.handler_fn(pid=99999)
                    else:
                        await tool_def.handler_fn()
                except RuntimeError:
                    pass
    finally:
        guardian.resume()

    halt_latencies_ms = []

    for cycle in range(100):
        # Trigger kill switch
        guardian.trigger(reason=f"SLA Benchmark cycle {cycle}")
        assert guardian.is_halted

        try:
            for tool_name in tools_to_test:
                tool_def = registry.get(tool_name)
                assert tool_def is not None, f"Tool {tool_name} not found in registry"

                t0 = time.perf_counter()
                with pytest.raises(RuntimeError) as exc_info:
                    # Provide dummy required arguments if any
                    if tool_name == "terminate_desktop_process":
                        await tool_def.handler_fn(pid=99999)
                    else:
                        await tool_def.handler_fn()
                t1 = time.perf_counter()

                latency_ms = (t1 - t0) * 1000.0
                halt_latencies_ms.append(latency_ms)

                assert "Guardian Kill Switch" in str(exc_info.value)
                assert latency_ms < 25.0, f"Guardian SLA breached by {tool_name}: {latency_ms:.4f}ms >= 25.0ms"
        finally:
            guardian.resume()

    assert len(halt_latencies_ms) == 100 * len(tools_to_test)

    mean_ms = statistics.mean(halt_latencies_ms)
    median_ms = statistics.median(halt_latencies_ms)
    max_ms = max(halt_latencies_ms)
    min_ms = min(halt_latencies_ms)

    print(f"\n[Guardian 100-Cycle SLA Benchmark ({len(halt_latencies_ms)} evaluations)]")
    print(f"Mean Latency:   {mean_ms:.4f} ms")
    print(f"Median Latency: {median_ms:.4f} ms")
    print(f"Min Latency:    {min_ms:.4f} ms")
    print(f"Max Latency:    {max_ms:.4f} ms (< 25.0 ms SLA)")

    assert max_ms < 25.0, f"Maximum halt latency {max_ms:.4f}ms exceeded 25.0ms hard SLA"
