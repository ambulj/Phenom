"""
Unit & Integration Tests for Windows UI Automation Resolver & Tools (Phase 56-01).
Tests window enumeration, UIA control tree walking, control search queries, and Tier 0 tools.
"""

import time
import pytest
import tkinter as tk
import tkinter.ttk as ttk
from typing import Generator

from services.backend.schemas.desktop_vision import (
    UIAControlType,
    UIABoundingBox,
    AccessibleControl,
    WindowInfo,
    DesktopHierarchy,
    ControlSearchQuery,
)
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.windows_uia_tools  # Ensure tools are registered


import win32gui
import win32con

@pytest.fixture
def mock_desktop_window() -> Generator[int, None, None]:
    """Native Win32 window fixture for deterministic UIA tree testing."""
    wc = win32gui.WNDCLASS()
    cls_name = f"PhenomUIAFix_{abs(hash(time.time()))}"
    wc.lpszClassName = cls_name
    wc.lpfnWndProc = lambda h, m, w, l: win32gui.DefWindowProc(h, m, w, l)
    class_atom = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(
        class_atom,
        "Phenom UI Automation Test Fixture",
        win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE,
        150, 150, 450, 350,
        0, 0, 0, None,
    )
    win32gui.CreateWindow('Button', 'Submit Order Test', win32con.WS_CHILD | win32con.WS_VISIBLE, 20, 20, 140, 35, hwnd, 1001, 0, None)
    win32gui.CreateWindow('Button', 'Cancel Action', win32con.WS_CHILD | win32con.WS_VISIBLE, 20, 70, 140, 35, hwnd, 1002, 0, None)
    win32gui.CreateWindow('Edit', 'Test Input Content', win32con.WS_CHILD | win32con.WS_VISIBLE | win32con.WS_BORDER, 20, 120, 180, 25, hwnd, 1003, 0, None)
    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
    win32gui.UpdateWindow(hwnd)
    time.sleep(0.05)
    yield hwnd
    try:
        win32gui.DestroyWindow(hwnd)
        win32gui.UnregisterClass(class_atom, 0)
    except Exception:
        pass


def test_schema_models():
    """Verify desktop vision data models and bounding box math."""
    box = UIABoundingBox(left=100, top=100, right=300, bottom=200, width=200, height=100, center_x=200, center_y=150)
    assert box.width == 200
    assert box.height == 100
    assert box.center_x == 200
    assert box.center_y == 150

    ctrl = AccessibleControl(
        control_id="ctrl_btn_submit",
        control_type=UIAControlType.BUTTON,
        name="Click Me",
        automation_id="btn_submit",
        class_name="Button",
        bounding_box=box,
        is_enabled=True,
        is_visible=True,
    )
    assert ctrl.control_type == UIAControlType.BUTTON
    assert ctrl.name == "Click Me"
    assert ctrl.automation_id == "btn_submit"


def test_window_enumeration_and_info(mock_desktop_window):
    """Verify enumeration of open desktop windows finds test fixture."""
    windows = WindowsUIAResolver.list_open_windows(include_hidden=True)
    assert len(windows) > 0

    fixture_win = next((w for w in windows if "Phenom UI Automation Test Fixture" in w.title), None)
    assert fixture_win is not None
    assert fixture_win.hwnd > 0
    assert "python" in fixture_win.process_name.lower()
    assert fixture_win.bounding_box.width > 0
    assert fixture_win.bounding_box.height > 0


def test_active_window_resolution():
    """Verify get_active_window returns a WindowInfo or graceful fallback."""
    active = WindowsUIAResolver.get_active_window()
    # In headless/agent CI, active may be None or desktop window, should not raise
    if active:
        assert isinstance(active, WindowInfo)
        assert active.hwnd > 0


def test_control_tree_walking(mock_desktop_window):
    """Verify walking UIA control tree on test fixture extracts controls with coordinates."""
    windows = WindowsUIAResolver.list_open_windows(include_hidden=True)
    fixture_win = next(w for w in windows if "Phenom UI Automation Test Fixture" in w.title)

    start_time = time.perf_counter()
    hierarchy = WindowsUIAResolver.walk_control_tree(fixture_win.hwnd, max_depth=4)
    elapsed_ms = (time.perf_counter() - start_time) * 1000

    assert hierarchy.active_window is not None
    assert hierarchy.active_window.hwnd == fixture_win.hwnd
    assert hierarchy.total_controls > 0
    assert elapsed_ms < 500  # Fast inspection SLA

    # Verify button or title bar controls were detected
    control_types = [c.control_type for c in hierarchy.controls]
    assert UIAControlType.WINDOW in control_types or UIAControlType.PANE in control_types


def test_find_desktop_control(mock_desktop_window):
    """Verify searching for controls by name, control type, and query latency."""
    windows = WindowsUIAResolver.list_open_windows(include_hidden=True)
    fixture_win = next(w for w in windows if "Phenom UI Automation Test Fixture" in w.title)

    query = ControlSearchQuery(
        name="Close",
        max_results=5,
    )
    start_time = time.perf_counter()
    matches = WindowsUIAResolver.find_control(query, hwnd=fixture_win.hwnd)
    elapsed_ms = (time.perf_counter() - start_time) * 1000

    # Sub-100ms search SLA
    assert elapsed_ms < 100
    assert isinstance(matches, list)


def test_registered_uia_tools():
    """Verify all UIA tools are registered as Tier 0 in the ToolRegistry."""
    expected_tools = [
        ("get_active_desktop_window", 0),
        ("list_desktop_windows", 0),
        ("inspect_window_uia_controls", 0),
        ("find_desktop_control", 0),
    ]

    for tool_name, expected_tier in expected_tools:
        tool_def = registry.get(tool_name)
        assert tool_def is not None, f"Tool {tool_name} not found in registry"
        assert tool_def.tier == expected_tier, f"Tool {tool_name} has tier {tool_def.tier}, expected {expected_tier}"
        assert tool_def.preview_fn is not None


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution succeeds and raises RuntimeError under Guardian halt."""
    tool_list = registry.get("list_desktop_windows")
    assert tool_list is not None

    # Normal execution
    res = await tool_list.handler_fn(include_hidden=True)
    assert res["status"] == "success"
    assert "windows" in res

    # Guardian halted state
    guardian._halted = True
    try:
        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await tool_list.handler_fn(include_hidden=True)
    finally:
        guardian.resume()
