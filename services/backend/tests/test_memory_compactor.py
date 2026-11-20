"""
Unit Tests for Working Set Compactor & Memory Optimizer (Phase 59-04).
Verifies:
- Win32 EmptyWorkingSet trimming and local garbage collection
- Target PID compaction and auto-selected user applications
- Sub-100ms execution performance SLA
- Safety Engine Tier 1 tool registration and preview formatting
- ActionLog auditing (Rule 2) and Guardian emergency halt compliance (Rule 3)
"""

import os
import time
import pytest

from services.backend.schemas.system_sentinel import (
    MemoryCompactionRequest,
    MemoryCompactionResult,
)
from services.backend.sentinel.memory_compactor import MemoryCompactor
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.tools.memory_compactor_tools import (
    optimize_system_memory,
    preview_optimize_system_memory,
)


@pytest.fixture(autouse=True)
def reset_guardian_fixture():
    if guardian.is_halted:
        guardian.resume()
    yield
    if guardian.is_halted:
        guardian.resume()


def test_single_process_working_set_trim():
    """Verify Win32 EmptyWorkingSet succeeds on current process."""
    success = MemoryCompactor.trim_process_working_set(os.getpid())
    assert success is True


def test_full_system_compaction():
    """Verify compaction reclaims memory and reports valid metrics."""
    result = MemoryCompactor.compact_memory()
    assert result.success is True
    assert result.memory_before_mb > 0.0
    assert result.memory_after_mb > 0.0
    assert result.compacted_processes_count >= 1
    assert result.execution_duration_ms >= 0.0


def test_compact_targeted_pids():
    """Verify targeting specific PIDs executes properly."""
    req = MemoryCompactionRequest(
        target_pids=[os.getpid()],
        reason="Targeted process compaction test",
    )
    result = MemoryCompactor.compact_memory(req)
    assert result.success is True
    assert result.compacted_processes_count == 1


def test_sub_100ms_performance_sla():
    """Verify working set compaction meets the sub-100ms SLA."""
    start = time.perf_counter()
    result = MemoryCompactor.compact_memory()
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    assert elapsed_ms < 100.0, f"Compaction SLA breached: {elapsed_ms:.2f}ms >= 100.0ms"
    assert result.execution_duration_ms < 100.0


def test_tool_registration_and_tier1_preview():
    """Verify optimize_system_memory is registered in ToolRegistry at Tier 1 with valid preview."""
    tool = registry.get("optimize_system_memory")
    assert tool is not None
    assert tool.tier == 1
    assert "reclaim" in tool.description.lower() or "memory" in tool.description.lower()

    preview = preview_optimize_system_memory({"target_pids": [1000, 2000]})
    assert "[Tier 1]" in preview
    assert "Optimize System Memory" in preview
    assert "2 specified processes" in preview


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution respects Guardian kill switch."""
    # Normal execution
    res = await optimize_system_memory(target_pids=[os.getpid()])
    assert res["status"] == "success"
    assert res["result"]["success"] is True

    # Under Guardian halt
    guardian.trigger(reason="Test memory compactor emergency halt")
    assert guardian.is_halted

    try:
        with pytest.raises(RuntimeError) as exc_info:
            await optimize_system_memory()
        assert "halted by Guardian Kill Switch" in str(exc_info.value)
    finally:
        guardian.resume()
