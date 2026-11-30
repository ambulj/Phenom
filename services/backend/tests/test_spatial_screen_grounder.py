"""
Unit & Integration Tests for Spatial Screen Grounder & Tools (Phase 56-02).
Tests in-memory OCR token extraction, spatial target grounding, and Tier 0 tools.
"""

import time
import pytest
import tkinter as tk
import tkinter.ttk as ttk
from typing import Generator
from PIL import Image, ImageDraw

from services.backend.schemas.desktop_vision import (
    OCRToken,
    ScreenPerceptionResult,
    GroundingMatch,
)
from services.backend.vision.spatial_screen_grounder import SpatialScreenGrounder
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.desktop_screen_tools  # Ensure tools are registered


import win32gui
import win32con

@pytest.fixture
def mock_desktop_window() -> Generator[int, None, None]:
    """Native Win32 window fixture for deterministic grounder testing."""
    wc = win32gui.WNDCLASS()
    cls_name = f"PhenomGroundFix_{abs(hash(time.time()))}"
    wc.lpszClassName = cls_name
    wc.lpfnWndProc = lambda h, m, w, l: win32gui.DefWindowProc(h, m, w, l)
    class_atom = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(
        class_atom,
        "Phenom Spatial Grounding Fixture",
        win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE,
        200, 200, 400, 300,
        0, 0, 0, None,
    )
    win32gui.CreateWindow('Button', 'Launch Sovereign Terminal', win32con.WS_CHILD | win32con.WS_VISIBLE, 20, 20, 200, 35, hwnd, 1001, 0, None)
    win32gui.CreateWindow('Static', 'System Grounding Active', win32con.WS_CHILD | win32con.WS_VISIBLE, 20, 70, 200, 25, hwnd, 1002, 0, None)
    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
    win32gui.UpdateWindow(hwnd)
    time.sleep(0.05)
    yield hwnd
    try:
        win32gui.DestroyWindow(hwnd)
        win32gui.UnregisterClass(class_atom, 0)
    except Exception:
        pass


def test_extract_tokens_from_synthetic_image():
    """Verify in-memory OCR extraction on synthetic image with zero disk footprint."""
    img = Image.new("RGB", (400, 120), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((30, 40), "Phenom Sovereign Grounder", fill="black")

    start_time = time.perf_counter()
    tokens = SpatialScreenGrounder.extract_tokens_from_image(img)
    elapsed_ms = (time.perf_counter() - start_time) * 1000

    assert len(tokens) > 0
    matched = any("phenom" in t.text.lower() or "grounder" in t.text.lower() for t in tokens)
    assert matched, f"Expected 'Phenom' or 'Grounder' in tokens: {[t.text for t in tokens]}"

    token = tokens[0]
    assert token.bounding_box.width > 0
    assert token.bounding_box.height > 0
    assert token.confidence > 0.3


def test_ground_target_with_uia_fixture(mock_desktop_window):
    """Verify ground_target locates window control via dual UIA/OCR pipeline."""
    hwnd = mock_desktop_window
    matches = SpatialScreenGrounder.ground_target(
        query="Launch Sovereign Terminal",
        hwnd=hwnd,
        fuzzy=True,
    )

    assert len(matches) > 0
    best_match = matches[0]
    assert "Launch Sovereign Terminal" in best_match.matched_text
    assert best_match.source in ("UIA", "OCR")
    assert best_match.center_x > 0
    assert best_match.center_y > 0


def test_perceive_window_execution():
    """Verify perceive_window returns valid ScreenPerceptionResult without crashing."""
    result = SpatialScreenGrounder.perceive_window()
    assert isinstance(result, ScreenPerceptionResult)
    assert result.scan_duration_ms >= 0.0


def test_registered_screen_tools():
    """Verify desktop screen tools are registered as Tier 0."""
    expected_tools = [
        ("capture_desktop_perception", 0),
        ("ground_desktop_target", 0),
    ]

    for tool_name, expected_tier in expected_tools:
        tool_def = registry.get(tool_name)
        assert tool_def is not None, f"Tool {tool_name} not found in registry"
        assert tool_def.tier == expected_tier
        assert tool_def.preview_fn is not None


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt(mock_desktop_window):
    """Verify tool execution succeeds and respects Guardian halt."""
    tool_ground = registry.get("ground_desktop_target")
    assert tool_ground is not None

    hwnd = mock_desktop_window
    # Normal execution
    res = await tool_ground.handler_fn(query="Launch Sovereign Terminal", hwnd=hwnd)
    assert res["status"] == "success"
    assert "matches" in res

    # Guardian halted state
    guardian._halted = True
    try:
        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await tool_ground.handler_fn(query="Launch Sovereign Terminal", hwnd=hwnd)
    finally:
        guardian.resume()
