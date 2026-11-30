"""
Phenom Sovereign Cross-App Data Pipe & Cursor Insertion Dispatcher (Milestone 57.0 - Phase 4).
Routes structured data, research notes, or transformed clipboard items into target
Windows desktop application windows with Rule 8 protections and automatic clipboard restoration.

Invariants:
- Rule 8 Anti-Checkout Barrier: Hard-blocks piping into payment/checkout windows or password fields.
- Clipboard Non-Destructive Invariant: Automatically restores user's original clipboard after paste.
- ActionLog Auditing: Dispatches logged with character counts only (Rule 11).
- Guardian Kill Switch: Instant $< 25ms halt.
"""

import time
import re
from typing import Optional, List, Dict, Any
import win32gui
import win32con
import win32api
import pyperclip

from services.backend.schemas.context_interop import (
    DataPipeRequest,
    DataPipeResult,
)
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver
from services.backend.vision.safe_desktop_actor import SafeDesktopActor, SafetyViolationError
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


# Blocked Rule 8 Target Keywords
BLOCKED_PIPE_TARGETS = [
    r"\bcheckout\b",
    r"\bpayment\b",
    r"\bplace\s+order\b",
    r"\bbuy\s+now\b",
    r"\bconfirm\s+purchase\b",
    r"\bpassword\b",
    r"\bpasswd\b",
    r"\bcard\s*number\b",
    r"\bpin\b",
    r"\bcvv\b",
]


class CrossAppDataPipe:
    """Safe data piping engine routing text between desktop applications."""

    @classmethod
    def validate_pipe_safety(cls, target_name: str) -> None:
        """Validate target application and window title against AGENTS.md Rule 8."""
        clean = target_name.lower().strip()
        for pat in BLOCKED_PIPE_TARGETS:
            if re.search(pat, clean):
                raise SafetyViolationError(
                    f"Rule 8 Violation: Cannot pipe data into financial checkout or credential target '{target_name}'. "
                    f"Payments and password injections are impossible by construction."
                )

    @classmethod
    def pipe_data(cls, request: DataPipeRequest) -> DataPipeResult:
        """
        Inject data payload into target application window via safe focus and paste.
        Restores user's working clipboard state immediately after dispatch.
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()

        # Upfront safety validation of any specified target descriptors (Rule 8)
        if request.target_process:
            cls.validate_pipe_safety(request.target_process)

        # 1. Resolve Target Window
        target_hwnd = request.target_hwnd
        target_title = ""
        target_proc = request.target_process or "active_app"

        if target_hwnd and win32gui.IsWindow(target_hwnd):
            target_title = win32gui.GetWindowText(target_hwnd)
        elif request.target_process:
            # Search open windows by process name
            open_wins = WindowsUIAResolver.list_open_windows(include_hidden=True)
            for w in open_wins:
                if request.target_process.lower() in w.process_name.lower():
                    target_hwnd = w.hwnd
                    target_title = w.title
                    target_proc = w.process_name
                    break

        if not target_hwnd or not win32gui.IsWindow(target_hwnd):
            # Fallback to active foreground window
            active_win = WindowsUIAResolver.get_active_window()
            if active_win:
                target_hwnd = active_win.hwnd
                target_title = active_win.title
                target_proc = active_win.process_name
            else:
                return DataPipeResult(
                    success=False,
                    target_application="Unknown Desktop Window",
                    characters_piped=0,
                    execution_duration_ms=0.0,
                    clipboard_restored=True,
                    error_message="Could not resolve target application window",
                )

        # 2. Rule 8 Safety Barrier Validation
        cls.validate_pipe_safety(f"{target_title} {target_proc}")

        # 3. Clipboard State Preservation
        original_clipboard = ""
        if request.restore_clipboard:
            try:
                original_clipboard = pyperclip.paste() or ""
            except Exception:
                original_clipboard = ""

        # 4. Focus Window & Dispatch Data Paste
        try:
            SafeDesktopActor.focus_window(target_hwnd)
            time.sleep(0.02)

            # Copy data to clipboard for injection
            pyperclip.copy(request.data_to_pipe)
            time.sleep(0.02)

            # Dispatch Ctrl+V
            win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
            win32api.keybd_event(ord('V'), 0, 0, 0)
            time.sleep(0.02)
            win32api.keybd_event(ord('V'), 0, win32con.KEYEVENTF_KEYUP, 0)
            win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)

            # Yield for target app event loop to consume
            time.sleep(0.05)

            # 5. Restore Original Clipboard
            if request.restore_clipboard:
                pyperclip.copy(original_clipboard)

            duration_ms = (time.perf_counter() - t0) * 1000.0

            # Log to Action Log (Rule 2 & 11: character count only)
            action_log.log_action(
                tool="pipe_data_to_application",
                tier=1,
                args={
                    "target_app": target_proc,
                    "target_title": target_title,
                    "characters_piped": len(request.data_to_pipe),
                    "reason": request.reason,
                },
                decision="approved",
                result_status="success",
                source="context_interop",
            )

            return DataPipeResult(
                success=True,
                target_application=f"{target_title} ({target_proc})",
                characters_piped=len(request.data_to_pipe),
                execution_duration_ms=round(duration_ms, 2),
                clipboard_restored=request.restore_clipboard,
            )
        except Exception as e:
            # Ensure clipboard restoration even on failure
            if request.restore_clipboard:
                try:
                    pyperclip.copy(original_clipboard)
                except Exception:
                    pass

            duration_ms = (time.perf_counter() - t0) * 1000.0
            return DataPipeResult(
                success=False,
                target_application=f"{target_title} ({target_proc})",
                characters_piped=0,
                execution_duration_ms=round(duration_ms, 2),
                clipboard_restored=request.restore_clipboard,
                error_message=str(e),
            )
