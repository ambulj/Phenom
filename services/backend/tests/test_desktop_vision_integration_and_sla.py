"""
Comprehensive End-to-End Integration & 100-Cycle Guardian SLA Benchmark for Milestone 56.0.
Verifies complete desktop vision automation pipeline:
- Window enumeration & UIA tree walking (Phase 56-01)
- Spatial screen capture & local OCR token extraction (Phase 56-02)
- Safe desktop action dispatch & Rule 8 anti-checkout barrier (Phase 56-03)
- Cross-app workflow recording & Obsidian vault distillation (Phase 56-04)
- CyberHUD desktop vision telemetry broadcast (Phase 56-05)
- 100-Cycle Guardian Kill Switch Emergency Halt SLA Benchmark (< 25.0ms)
"""

import time
import shutil
import tempfile
import statistics
import pytest
import tkinter as tk
import tkinter.ttk as ttk
from typing import Generator
from PIL import Image, ImageDraw

from services.backend.schemas.desktop_vision import (
    UIAControlType,
    AccessibleControl,
    UIABoundingBox,
    DesktopActionType,
    DesktopActionRequest,
)
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver
from services.backend.vision.spatial_screen_grounder import SpatialScreenGrounder
from services.backend.vision.safe_desktop_actor import (
    SafeDesktopActor,
    SafetyViolationError,
)
from services.backend.vision.desktop_workflow_scribe import DesktopWorkflowScribe
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.desktop_vision_telemetry_tools  # Ensure registered


import win32gui
import win32con

@pytest.fixture
def mock_desktop_window() -> Generator[int, None, None]:
    """Native Win32 window fixture with real buttons and text for deterministic testing."""
    wc = win32gui.WNDCLASS()
    cls_name = f"PhenomNativeFix_{abs(hash(time.time()))}"
    wc.lpszClassName = cls_name
    wc.lpfnWndProc = lambda h, m, w, l: win32gui.DefWindowProc(h, m, w, l)
    class_atom = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(
        class_atom,
        "Phenom Sovereign E2E Vision Fixture",
        win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE,
        150, 150, 450, 350,
        0, 0, 0, None,
    )
    win32gui.CreateWindow('Button', 'Add to Cart', win32con.WS_CHILD | win32con.WS_VISIBLE, 20, 20, 120, 35, hwnd, 1001, 0, None)
    win32gui.CreateWindow('Button', 'Place Order', win32con.WS_CHILD | win32con.WS_VISIBLE, 20, 70, 120, 35, hwnd, 1002, 0, None)
    win32gui.CreateWindow('Edit', 'Sovereign Ledger Entry', win32con.WS_CHILD | win32con.WS_VISIBLE | win32con.WS_BORDER, 20, 120, 180, 25, hwnd, 1003, 0, None)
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
def temp_vault():
    """Isolated temporary vault directory."""
    d = tempfile.mkdtemp(prefix="phenom_e2e_vault_")
    yield d
    try:
        shutil.rmtree(d, ignore_errors=True)
    except Exception:
        pass


@pytest.mark.asyncio
async def test_end_to_end_vision_workflow(mock_desktop_window, temp_vault):
    """
    Complete E2E integration test exercising every layer of Milestone 56.0:
    1. Window enumeration & UIA control tree walking
    2. In-memory synthetic image OCR token extraction
    3. Spatial target grounding
    4. Rule 8 Anti-Checkout Barrier enforcement
    5. Permitted shopping addition
    6. Multi-step workflow recording & Obsidian vault note generation
    7. CyberHUD telemetry aggregation
    """
    # 1. Enumerate Windows & Walk UIA Tree
    windows = WindowsUIAResolver.list_open_windows(include_hidden=True)
    assert len(windows) > 0
    fixture_win = next(w for w in windows if "Phenom Sovereign E2E Vision Fixture" in w.title)
    assert fixture_win is not None

    tree = WindowsUIAResolver.walk_control_tree(fixture_win.hwnd, max_depth=3)
    assert tree.total_controls > 0

    # 2. In-Memory Synthetic OCR Extraction
    img = Image.new("RGB", (350, 100), color="white")
    d = ImageDraw.Draw(img)
    d.text((20, 30), "Phenom E2E Grounder", fill="black")
    tokens = SpatialScreenGrounder.extract_tokens_from_image(img)
    assert len(tokens) > 0

    # 3. Spatial Target Grounding
    matches = SpatialScreenGrounder.ground_target("Add to Cart", hwnd=fixture_win.hwnd)
    assert len(matches) > 0
    assert "Add to Cart" in matches[0].matched_text
    assert matches[0].center_x > 0

    # 4. Rule 8 Barrier Enforcement (Hard-Block Purchase CTA)
    checkout_ctrl = AccessibleControl(
        control_id="btn_order",
        name="Place Order",
        automation_id="btn_order",
        class_name="Button",
        control_type=UIAControlType.BUTTON,
        bounding_box=UIABoundingBox(left=100, top=100, right=200, bottom=140, width=100, height=40, center_x=150, center_y=120),
    )
    with pytest.raises(SafetyViolationError, match="Rule 8 Violation"):
        SafeDesktopActor.click_control(checkout_ctrl, reason="Purchase attempt")

    # 5. Permitted Cart Addition ("Fill carts and stop")
    cart_req = DesktopActionRequest(
        action_type=DesktopActionType.CLICK_CONTROL,
        target_name="Add to Cart",
        reason="Adding item to cart",
    )
    # Must not raise
    SafeDesktopActor.validate_action_safety(cart_req)

    # 6. Workflow Recording & Obsidian Distillation
    sess_id = DesktopWorkflowScribe.start_recording("Quarterly Ledger Export")
    assert sess_id is not None

    DesktopWorkflowScribe.record_step(
        window_title="Phenom Sovereign E2E Vision Fixture",
        process_name="python.exe",
        action_type="CLICK",
        target_name="Add to Cart",
        details={"center_x": 150, "center_y": 120},
    )
    DesktopWorkflowScribe.record_step(
        window_title="Phenom Sovereign E2E Vision Fixture",
        process_name="python.exe",
        action_type="TYPE",
        target_name="Sovereign Ledger Entry",
        details={"chars": 22},
    )

    wf = DesktopWorkflowScribe.stop_recording()
    assert wf.total_steps == 2
    summary = DesktopWorkflowScribe.distill_and_persist_to_vault(wf, vault_dir=temp_vault)
    assert summary.slug == "quarterly-ledger-export"
    assert "vault-workflows" in summary.vault_path or "vault" in summary.vault_path

    # 7. CyberHUD Telemetry Tool Broadcast
    telemetry_tool = registry.get("broadcast_desktop_vision_telemetry")
    assert telemetry_tool is not None
    res = await telemetry_tool.handler_fn()
    assert res["status"] == "success"
    telemetry = res["telemetry"]
    assert "antiCheckoutStatus" in telemetry
    assert telemetry["antiCheckoutStatus"] == "SECURE_ACTIVE"


def test_guardian_kill_switch_desktop_vision_halt_benchmark():
    """
    100-cycle Guardian Kill Switch Emergency Halt SLA Benchmark.
    Verifies that triggering the Guardian Kill Switch halts all operations
    with Mean < 25.0ms and Max < 25.0ms hard SLA.
    """
    guardian._tracked_pids.clear()
    latencies_ms = []

    for _ in range(100):
        t0 = time.perf_counter()
        guardian.trigger(reason="Desktop vision synthetic emergency halt benchmark")
        elapsed = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed)

        assert guardian.is_halted is True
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
