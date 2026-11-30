"""
Comprehensive End-to-End Integration & 100-Cycle Guardian SLA Benchmark for Milestone 57.0.
Verifies complete context fusion and intelligent clipboard pipeline:
- Encrypted clipboard history & automated credential redaction (Phase 57-01)
- Universal polyglot data transformer for JSON/CSV/MD/YAML/Python (Phase 57-02)
- Active multi-app context fusion harvesting (Phase 57-03)
- Sovereign cross-app data pipe & clipboard preservation (Phase 57-04)
- CyberHUD context interop telemetry broadcast (Phase 57-05)
- 100-Cycle Guardian Kill Switch Emergency Halt SLA Benchmark (< 25.0ms)
"""

import time
import statistics
import pytest
from typing import Generator
import win32gui
import win32con
import pyperclip

from services.backend.schemas.context_interop import (
    DataFormat,
    TransformRequest,
    DataPipeRequest,
    ClipboardContentType,
)
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager
from services.backend.interop.polyglot_data_transformer import PolyglotDataTransformer
from services.backend.interop.multi_app_context_harvester import MultiAppContextHarvester
from services.backend.interop.cross_app_data_pipe import CrossAppDataPipe
from services.backend.vision.safe_desktop_actor import SafetyViolationError
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.context_interop_telemetry_tools  # Ensure registered


@pytest.fixture
def mock_target_window() -> Generator[int, None, None]:
    """Native Win32 window fixture with text controls for deterministic data piping tests."""
    wc = win32gui.WNDCLASS()
    cls_name = f"PhenomInteropFix_{abs(hash(time.time()))}"
    wc.lpszClassName = cls_name
    wc.lpfnWndProc = lambda h, m, w, l: win32gui.DefWindowProc(h, m, w, l)
    class_atom = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(
        class_atom,
        "Phenom Sovereign Context Pipe Target",
        win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE,
        180, 180, 480, 360,
        0, 0, 0, None,
    )
    win32gui.CreateWindow('Edit', 'Initial Content', win32con.WS_CHILD | win32con.WS_VISIBLE | win32con.WS_BORDER, 20, 20, 240, 30, hwnd, 2001, 0, None)
    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
    win32gui.UpdateWindow(hwnd)
    time.sleep(0.05)
    yield hwnd
    try:
        win32gui.DestroyWindow(hwnd)
        win32gui.UnregisterClass(class_atom, 0)
    except Exception:
        pass


@pytest.fixture
def clean_clipboard_state():
    """Ensure clipboard cache and history are reset for isolated testing."""
    mgr = ClipboardHistoryManager.get_instance()
    mgr._latest_item = None
    mgr._last_content_hash = None
    yield
    mgr._latest_item = None
    mgr._last_content_hash = None


@pytest.mark.asyncio
async def test_end_to_end_context_interop_pipeline(mock_target_window, clean_clipboard_state):
    """
    Complete E2E integration test exercising every layer of Milestone 57.0:
    1. Clipboard recording with credential redaction (Rule 11)
    2. Polyglot transformation (JSON -> CSV -> Markdown)
    3. Active multi-app context harvesting
    4. Cross-app data pipe with clipboard preservation
    5. Rule 8 anti-checkout barrier
    6. CyberHUD telemetry broadcasting
    """
    # 1. Clipboard recording & credential redaction
    mgr = ClipboardHistoryManager.get_instance()
    raw_snippet = '{"api_key": "sk-ant-live0123456789abcdef01234567", "project": "Phenom OS", "count": 42}'
    item = mgr.record_clipboard_content(raw_snippet)
    assert item is not None
    assert item.is_redacted is True
    assert "sk-ant-live" not in item.content
    assert "[REDACTED_API_KEY]" in item.content or "[REDACTED_PASSWORD]" in item.content
    assert item.content_type == ClipboardContentType.JSON

    # 2. Polyglot transformation
    json_data = '[{"id": 1, "name": "Titan"}, {"id": 2, "name": "Atlas"}]'
    csv_res = PolyglotDataTransformer.transform(
        TransformRequest(source_text=json_data, target_format=DataFormat.CSV)
    )
    assert csv_res.success is True
    assert "id,name" in csv_res.transformed_text

    md_res = PolyglotDataTransformer.transform(
        TransformRequest(source_text=csv_res.transformed_text, target_format=DataFormat.MARKDOWN_TABLE)
    )
    assert md_res.success is True
    assert "| id | name |" in md_res.transformed_text

    # 3. Active multi-app context harvesting (< 100ms SLA)
    t0 = time.perf_counter()
    snapshot = MultiAppContextHarvester.harvest_context()
    harvest_latency_ms = (time.perf_counter() - t0) * 1000.0
    assert snapshot is not None
    assert harvest_latency_ms < 100.0
    assert snapshot.recent_clipboard_snippet is not None

    # 4. Cross-app data pipe with original clipboard preservation
    original_clipboard = "OPERATOR_SAVED_CLIPBOARD_TEXT_9988"
    pyperclip.copy(original_clipboard)

    pipe_result = CrossAppDataPipe.pipe_data(
        DataPipeRequest(
            data_to_pipe=md_res.transformed_text,
            target_hwnd=mock_target_window,
            restore_clipboard=True,
        )
    )
    assert pipe_result.success is True
    assert pipe_result.characters_piped == len(md_res.transformed_text)
    assert pipe_result.clipboard_restored is True

    # Verify clipboard was restored
    restored_text = pyperclip.paste()
    assert restored_text == original_clipboard

    # 5. Rule 8 Anti-Checkout Barrier enforcement
    with pytest.raises(SafetyViolationError) as exc_info:
        CrossAppDataPipe.pipe_data(
            DataPipeRequest(
                data_to_pipe="credit_card_data",
                target_process="Amazon.com: Checkout & Payment Portal",
            )
        )
    assert "Rule 8" in str(exc_info.value) or "Safety Violation" in str(exc_info.value)

    # 6. CyberHUD Telemetry Tool Broadcast
    telemetry_tool = registry.get("broadcast_context_interop_telemetry")
    assert telemetry_tool is not None
    res = await telemetry_tool.handler_fn()
    assert res["status"] == "success"
    telemetry = res["telemetry"]
    assert "activeWindow" in telemetry
    assert "latestClipboard" in telemetry
    assert "harvestLatencyMs" in telemetry
    assert telemetry["isGuardianHalted"] is False


def test_guardian_kill_switch_interop_halt_benchmark():
    """
    100-cycle Guardian Kill Switch Emergency Halt SLA Benchmark.
    Verifies that triggering the Guardian Kill Switch halts all operations
    with Mean < 25.0ms and Max < 25.0ms hard SLA.
    """
    guardian._tracked_pids.clear()
    latencies_ms = []

    for _ in range(100):
        t0 = time.perf_counter()
        guardian.trigger(reason="Context interop synthetic emergency halt benchmark")
        elapsed = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed)

        assert guardian.is_halted is True

        # Test that interop methods fail immediately under halt
        with pytest.raises(RuntimeError) as exc_info:
            CrossAppDataPipe.pipe_data(
                DataPipeRequest(data_to_pipe="test", target_process="notepad.exe")
            )
        assert "halted by Guardian Kill Switch" in str(exc_info.value)

        guardian.resume()
        time.sleep(0.001)  # Micro-yield

    mean_ms = statistics.mean(latencies_ms)
    median_ms = statistics.median(latencies_ms)
    p95_ms = statistics.quantiles(latencies_ms, n=20)[18]
    max_ms = max(latencies_ms)

    print(
        f"\n[Guardian SLA Benchmark] 100 Cycles: "
        f"Mean: {mean_ms:.4f}ms | Median: {median_ms:.4f}ms | "
        f"P95: {p95_ms:.4f}ms | Max: {max_ms:.4f}ms (Target: < 25.0ms)"
    )

    assert mean_ms < 25.0, f"Mean latency {mean_ms}ms exceeded 25.0ms SLA"
    assert max_ms < 25.0, f"Max latency {max_ms}ms exceeded 25.0ms SLA"
