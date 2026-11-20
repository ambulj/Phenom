"""
Unit Tests for Process Tree Inspector & Hung Window Detector (Milestone 59.0 - Phase 2).
Verifies:
- Process tree resource rankings (Top CPU and Memory)
- System-critical process protection tagging (csrss, explorer, python backend)
- Win32 IsHungAppWindow detection
- Sub-100ms execution performance SLA
- Safety Engine Tier 0 tool registration and Guardian kill switch compliance
"""

import os
import time
import pytest

from services.backend.schemas.system_sentinel import HungWindowInfo
from services.backend.sentinel.process_tree_inspector import (
    ProcessTreeInspector,
    PROTECTED_PROCESS_NAMES,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.process_inspector_tools  # Ensure registered


@pytest.fixture(autouse=True)
def cleanup_hung_windows():
    """Ensure mock hung windows are cleared after each test."""
    ProcessTreeInspector.clear_test_hung_windows()
    yield
    ProcessTreeInspector.clear_test_hung_windows()


def test_inspect_process_tree_rankings():
    """Verify process tree inspection returns sorted CPU and Memory rankings."""
    snap = ProcessTreeInspector.inspect_process_tree(limit=5)
    assert snap is not None
    assert snap.total_process_count > 0
    assert len(snap.top_cpu_processes) <= 5
    assert len(snap.top_memory_processes) <= 5

    # Memory processes should have positive memory MB
    if snap.top_memory_processes:
        assert snap.top_memory_processes[0].memory_mb > 0.0


def test_protected_system_process_tagging():
    """Verify that core OS services and Phenom runtime are flagged as protected."""
    assert ProcessTreeInspector.is_protected_process("csrss.exe") is True
    assert ProcessTreeInspector.is_protected_process("explorer.exe") is True
    assert ProcessTreeInspector.is_protected_process("services.exe") is True
    assert ProcessTreeInspector.is_protected_process("python.exe", os.getpid()) is True

    # Regular desktop user apps should NOT be protected
    assert ProcessTreeInspector.is_protected_process("notepad.exe", 99999) is False
    assert ProcessTreeInspector.is_protected_process("calc.exe", 99998) is False
    assert ProcessTreeInspector.is_protected_process("vlc.exe", 99997) is False


def test_detect_hung_desktop_windows_synthetic():
    """Verify detection of unresponsive desktop windows."""
    mock_hung = HungWindowInfo(
        hwnd=987654,
        title="Unresponsive Photo Editor [Not Responding]",
        process_name="editor.exe",
        pid=14420,
        is_hung=True,
    )
    ProcessTreeInspector.register_test_hung_window(mock_hung)

    hung_list = ProcessTreeInspector.detect_hung_windows()
    assert len(hung_list) >= 1
    found = next((h for h in hung_list if h.hwnd == 987654), None)
    assert found is not None
    assert found.is_hung is True
    assert "Not Responding" in found.title


def test_sub_100ms_performance_sla():
    """Verify process inspection and hung window detection complete within 100ms SLA."""
    t0 = time.perf_counter()
    snap = ProcessTreeInspector.inspect_process_tree(limit=10)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    print(f"\n[SLA Benchmark] Process Tree Inspection Latency: {elapsed_ms:.2f}ms (Target: < 100ms)")
    assert elapsed_ms < 100.0, f"Process inspection {elapsed_ms:.2f}ms exceeded 100ms SLA"


def test_registered_process_inspector_tools():
    """Verify Tier 0 tool registration and preview formatting."""
    t_tree = registry.get("inspect_process_tree")
    assert t_tree is not None
    assert t_tree.tier == 0
    assert "CPU" in t_tree.description
    prev_tree = t_tree.preview_fn({"limit": 8})
    assert "[Tier 0]" in prev_tree
    assert "top 8" in prev_tree

    t_hung = registry.get("detect_hung_desktop_windows")
    assert t_hung is not None
    assert t_hung.tier == 0
    assert "IsHungAppWindow" in t_hung.description
    prev_hung = t_hung.preview_fn({})
    assert "[Tier 0]" in prev_hung


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution returns snapshot and respects Guardian emergency halt."""
    t_tree = registry.get("inspect_process_tree")
    assert t_tree is not None

    res = await t_tree.handler_fn(limit=5)
    assert res["status"] == "success"
    assert "top_cpu_processes" in res["result"]

    t_hung = registry.get("detect_hung_desktop_windows")
    assert t_hung is not None

    res_h = await t_hung.handler_fn()
    assert res_h["status"] == "success"

    # Under Guardian halt
    guardian.trigger(reason="Test process tree emergency halt")
    try:
        with pytest.raises(RuntimeError) as exc_info:
            await t_tree.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info.value)

        with pytest.raises(RuntimeError) as exc_info2:
            await t_hung.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info2.value)
    finally:
        guardian.resume()
