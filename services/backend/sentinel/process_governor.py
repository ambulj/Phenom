"""
Sovereign Process Governor & Safe Termination Dispatcher (Milestone 59.0 - Phase 3).
Provides secure, audited process termination with:
- Strict protection barrier: Hard-block terminating protected system processes
  (csrss.exe, smss.exe, wininit.exe, services.exe, lsass.exe, explorer.exe, python.exe)
  via SafetyViolationError (Rule 10).
- Two-stage termination: Graceful closure (WM_CLOSE + proc.terminate()) before force-kill.
- Immutable ActionLog auditing for all process termination operations (Rule 2).
"""

import os
import time
from typing import Optional, Dict, Any, List
import psutil
import win32gui
import win32process
import win32con

from services.backend.schemas.system_sentinel import (
    ProcessTerminateRequest,
    ProcessTerminateResult,
)
from services.backend.sentinel.process_tree_inspector import PROTECTED_PROCESS_NAMES
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class SafetyViolationError(PermissionError):
    """Raised when an action violates Phenom safety boundaries (e.g., Rule 10 protection)."""
    pass


class ProcessGovernor:
    """Manages safe process termination with strict OS protection barriers."""

    @classmethod
    def is_protected_process(cls, pid: int, process_name: Optional[str] = None) -> bool:
        """Check if target PID or process name is protected from termination."""
        if pid <= 4 or pid == os.getpid():
            return True

        if process_name:
            clean_name = process_name.lower().strip()
            if clean_name in PROTECTED_PROCESS_NAMES or clean_name.replace(".exe", "") in PROTECTED_PROCESS_NAMES:
                return True

        if psutil.pid_exists(pid):
            try:
                proc = psutil.Process(pid)
                pname = proc.name().lower().strip()
                if pname in PROTECTED_PROCESS_NAMES or pname.replace(".exe", "") in PROTECTED_PROCESS_NAMES:
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                # If access is denied, treat as protected system process
                return True

        return False

    @classmethod
    def terminate_process(cls, request: ProcessTerminateRequest) -> ProcessTerminateResult:
        """
        Safely terminate a desktop process subject to safety barriers and auditing.
        Raises SafetyViolationError if target is a protected system process.
        """
        start_time = time.perf_counter()

        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        # 1. Protection Barrier Validation (Rule 10)
        if cls.is_protected_process(request.pid, request.process_name):
            target_desc = request.process_name or f"PID {request.pid}"
            err_msg = (
                f"Termination of protected system process '{target_desc}' (PID {request.pid}) "
                f"is strictly forbidden by Phenom Safety Rule 10 / AGENTS.md."
            )
            action_log.log_action(
                tool="terminate_desktop_process",
                tier=1,
                args={"pid": request.pid, "process_name": request.process_name, "reason": request.reason},
                decision="blocked",
                result_status="blocked",
                error=err_msg,
                source="desktop",
            )
            raise SafetyViolationError(err_msg)

        # 2. Check if process exists
        if not psutil.pid_exists(request.pid):
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            return ProcessTerminateResult(
                success=False,
                pid=request.pid,
                process_name=request.process_name or "unknown",
                termination_method="NONE",
                execution_duration_ms=round(duration_ms, 2),
                error_message=f"Process PID {request.pid} does not exist.",
            )

        try:
            proc = psutil.Process(request.pid)
            actual_name = proc.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            return ProcessTerminateResult(
                success=False,
                pid=request.pid,
                process_name=request.process_name or "unknown",
                termination_method="NONE",
                execution_duration_ms=round(duration_ms, 2),
                error_message=f"Cannot inspect process {request.pid}: {str(exc)}",
            )

        # 3. Double-check live process name against protected list
        if cls.is_protected_process(request.pid, actual_name):
            err_msg = (
                f"Termination of protected system process '{actual_name}' (PID {request.pid}) "
                f"is strictly forbidden by Phenom Safety Rule 10 / AGENTS.md."
            )
            action_log.log_action(
                tool="terminate_desktop_process",
                tier=1,
                args={"pid": request.pid, "process_name": actual_name, "reason": request.reason},
                decision="blocked",
                result_status="blocked",
                error=err_msg,
                source="desktop",
            )
            raise SafetyViolationError(err_msg)

        # 4. Verify expected process name if supplied
        if request.process_name and request.process_name.lower().strip() not in actual_name.lower():
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            return ProcessTerminateResult(
                success=False,
                pid=request.pid,
                process_name=actual_name,
                termination_method="NONE",
                execution_duration_ms=round(duration_ms, 2),
                error_message=f"Process name mismatch: expected '{request.process_name}', found '{actual_name}'.",
            )

        # 5. Dispatch Termination
        termination_method = "GRACEFUL_CLOSE"
        try:
            if not request.force_kill:
                # Attempt graceful WM_CLOSE on all top-level windows of this process
                cls._send_wm_close_to_process_windows(request.pid)
                proc.terminate()
                try:
                    proc.wait(timeout=1.5)
                except psutil.TimeoutExpired:
                    # Application failed to exit gracefully; escalate to force kill
                    proc.kill()
                    proc.wait(timeout=1.0)
                    termination_method = "FORCE_TERMINATE"
            else:
                proc.kill()
                proc.wait(timeout=1.0)
                termination_method = "FORCE_TERMINATE"

            success = True
            err_text = None
        except psutil.NoSuchProcess:
            success = True
            err_text = None
        except Exception as exc:
            success = False
            err_text = f"Termination error: {str(exc)}"

        duration_ms = (time.perf_counter() - start_time) * 1000.0

        # 6. Audit to ActionLog (Rule 2)
        action_log.log_action(
            tool="terminate_desktop_process",
            tier=1,
            args={
                "pid": request.pid,
                "process_name": actual_name,
                "termination_method": termination_method,
                "force_kill": request.force_kill,
                "reason": request.reason,
            },
            decision="approved",
            result_status="success" if success else "failed",
            error=err_text,
            source="desktop",
        )

        return ProcessTerminateResult(
            success=success,
            pid=request.pid,
            process_name=actual_name,
            termination_method=termination_method,
            execution_duration_ms=round(duration_ms, 2),
            error_message=err_text,
        )

    @classmethod
    def _send_wm_close_to_process_windows(cls, target_pid: int) -> None:
        """Enumerate top-level windows belonging to target_pid and post WM_CLOSE."""
        def enum_handler(hwnd, _):
            try:
                if win32gui.IsWindow(hwnd):
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    if pid == target_pid:
                        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            except Exception:
                pass
            return True

        try:
            win32gui.EnumWindows(enum_handler, None)
        except Exception:
            pass
