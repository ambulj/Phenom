"""
Unit & Integration Tests for Cross-App Data Pipe & Cursor Insertion Dispatcher (Phase 57-04).
Tests Rule 8 checkout protection, clipboard state preservation, dispatch execution, and Tier 1 tools.
"""

import time
import pytest
import win32gui
import win32con
import pyperclip
from typing import Generator

from services.backend.schemas.context_interop import (
    DataPipeRequest,
    DataPipeResult,
)
from services.backend.interop.cross_app_data_pipe import CrossAppDataPipe
from services.backend.vision.safe_desktop_actor import SafetyViolationError
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.data_pipe_tools  # Ensure registered


@pytest.fixture
def mock_pipe_window() -> Generator[int, None, None]:
    """Native Win32 window fixture with an edit control for safe paste testing."""
    wc = win32gui.WNDCLASS()
    cls_name = f"PhenomPipeFix_{abs(hash(time.time()))}"
    wc.lpszClassName = cls_name
    wc.lpfnWndProc = lambda h, m, w, l: win32gui.DefWindowProc(h, m, w, l)
    class_atom = win32gui.RegisterClass(wc)
    hwnd = win32gui.CreateWindow(
        class_atom,
        "Phenom Data Pipe Target Window",
        win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE,
        150, 150, 400, 300,
        0, 0, 0, None,
    )
    edit_hwnd = win32gui.CreateWindow(
        'Edit',
        '',
        win32con.WS_CHILD | win32con.WS_VISIBLE | win32con.WS_BORDER,
        20, 20, 250, 40,
        hwnd,
        1001,
        0,
        None,
    )
    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
    win32gui.UpdateWindow(hwnd)
    time.sleep(0.05)
    yield hwnd
    try:
        win32gui.DestroyWindow(hwnd)
        win32gui.UnregisterClass(class_atom, 0)
    except Exception:
        pass


def test_rule8_pipe_safety_barrier():
    """Verify Rule 8 barrier prevents piping into financial checkout or password dialogs."""
    blocked_targets = [
        "Payment Processing Dialog",
        "Checkout Screen - Cart Total",
        "Place Order Confirmation",
        "Mastercard Card Number Entry",
        "Enter Account Password",
        "Security PIN Verification",
    ]

    for target in blocked_targets:
        with pytest.raises(SafetyViolationError, match="Rule 8 Violation"):
            CrossAppDataPipe.validate_pipe_safety(target)


def test_clipboard_preservation_and_pipe(mock_pipe_window):
    """Verify data is piped and user's original clipboard is strictly preserved."""
    original_clip = "Important User Unrelated Clipboard Content"
    pyperclip.copy(original_clip)

    payload = "def sovereign_function():\n    return 'phenom'"
    req = DataPipeRequest(
        target_hwnd=mock_pipe_window,
        data_to_pipe=payload,
        restore_clipboard=True,
        reason="Unit test injection",
    )

    result = CrossAppDataPipe.pipe_data(req)

    assert result.success is True
    assert result.characters_piped == len(payload)
    assert result.clipboard_restored is True

    # Crucial AGENTS.md Invariant: User clipboard must be unchanged
    time.sleep(0.05)
    restored_clip = pyperclip.paste()
    assert restored_clip == original_clip


def test_registered_pipe_tools():
    """Verify pipe tool registered as Tier 1."""
    tool_def = registry.get("pipe_data_to_application")
    assert tool_def is not None
    assert tool_def.tier == 1
    assert tool_def.preview_fn is not None

    preview = tool_def.preview_fn({"data": "sample", "target_process": "code.exe"})
    assert "[Tier 1]" in preview
    assert "code.exe" in preview


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt(mock_pipe_window):
    """Verify tool execution succeeds and respects Guardian halt."""
    tool_def = registry.get("pipe_data_to_application")
    assert tool_def is not None

    res = await tool_def.handler_fn(
        data="Phenom Pipeline Test",
        target_hwnd=mock_pipe_window,
        restore_clipboard=True,
    )
    assert res["status"] == "success"

    # Guardian halted state
    guardian._halted = True
    try:
        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await tool_def.handler_fn(
                data="Blocked Injected Data",
                target_hwnd=mock_pipe_window,
            )
    finally:
        guardian.resume()
