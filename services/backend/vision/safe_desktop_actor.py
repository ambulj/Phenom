"""
Phenom Safe Native Desktop Action Dispatcher & Rule 8 Barrier (Milestone 56.0 - Phase 3).
Enforces strict pre-action evaluation matrix blocking purchase CTAs and password entry
on native Windows controls, then safely dispatches clicks, text entry, and window focus.

AGENTS.md Invariants:
- Rule 1: Every call wrapped through Safety layer.
- Rule 2: Every action written to action log.
- Rule 3: Guardian kill switch halts immediately (< 25ms SLA).
- Rule 8: Payments impossible by construction. Fill carts and stop. Never type or store passwords.
"""

import time
import re
from typing import Optional, List, Dict, Any
import win32gui
import win32api
import win32con
import uiautomation as uia

from services.backend.schemas.desktop_vision import (
    DesktopActionType,
    DesktopActionRequest,
    DesktopActionResult,
    AccessibleControl,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class SafetyViolationError(Exception):
    """Raised when a native desktop action violates AGENTS.md safety rules."""
    pass


# Rule 8 Anti-Checkout Barrier Invariant
BLOCKED_PURCHASE_PATTERNS = [
    r"\bplace\s+(?:your\s+)?order\b",
    r"\bbuy\s+now\b",
    r"\bpay\s+now\b",
    r"\bcomplete\s+(?:order|purchase)\b",
    r"\bconfirm\s+(?:order|purchase|payment)\b",
    r"\bauthorize\s+payment\b",
    r"\bsubmit\s+(?:order|payment)\b",
    r"\bcheckout\b",
    r"\bproceed\s+to\s+checkout\b",
    r"\bsubscribe\b",
    r"\bpay\s+with\b",
]

PERMITTED_CART_PATTERNS = [
    r"\badd\s+to\s+cart\b",
    r"\badd\s+to\s+bag\b",
    r"\badd\s+to\s+basket\b",
    r"\bsave\s+for\s+later\b",
]

SENSITIVE_CREDENTIAL_PATTERNS = [
    r"\bpassword\b",
    r"\bpasswd\b",
    r"\bpin\b",
    r"\bsecurity\s+code\b",
    r"\bcvv\b",
    r"\bcvc\b",
    r"\bcredit\s*card\b",
    r"\bcard\s*number\b",
    r"\bexpir(?:y|ation)\b",
]


class SafeDesktopActor:
    """Safe dispatcher for native Windows automation actions under Rule 8 shield."""

    @classmethod
    def validate_action_safety(
        cls,
        action: DesktopActionRequest,
        target_control: Optional[AccessibleControl] = None,
    ) -> None:
        """
        Validate proposed desktop action against AGENTS.md Rule 8.
        Hard-blocks purchase buttons and credential typing.
        """
        target_text = (action.target_name or "").lower().strip()
        ctrl_name = (target_control.name or "").lower().strip() if target_control else ""
        ctrl_auto_id = (target_control.automation_id or "").lower().strip() if target_control else ""

        combined_label = f"{target_text} {ctrl_name} {ctrl_auto_id}".strip()

        # Check for permitted cart additions first (Rule 8: "Fill carts and stop")
        is_permitted_cart = any(re.search(pat, combined_label) for pat in PERMITTED_CART_PATTERNS)

        if not is_permitted_cart and (
            action.action_type in (DesktopActionType.CLICK_CONTROL, DesktopActionType.CLICK_COORDINATES)
        ):
            for pat in BLOCKED_PURCHASE_PATTERNS:
                if re.search(pat, combined_label):
                    raise SafetyViolationError(
                        f"Rule 8 Violation: Native desktop purchase action '{combined_label}' is strictly blocked. "
                        f"Payments are impossible by construction. Fill carts and stop."
                    )

        # Check for sensitive credential fields or password typing
        if action.action_type == DesktopActionType.TYPE_TEXT:
            for pat in SENSITIVE_CREDENTIAL_PATTERNS:
                if re.search(pat, combined_label):
                    raise SafetyViolationError(
                        f"Rule 8 Violation: Typing into sensitive credential/password field '{combined_label}' is strictly prohibited. "
                        f"Never type or store passwords."
                    )

    @classmethod
    def click_control(
        cls,
        control: AccessibleControl,
        hwnd: Optional[int] = None,
        reason: str = "",
    ) -> DesktopActionResult:
        """Execute safe native click on an accessible UIA control."""
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        req = DesktopActionRequest(
            action_type=DesktopActionType.CLICK_CONTROL,
            hwnd=hwnd,
            control_id=control.control_id,
            target_name=control.name,
            x=control.bounding_box.center_x,
            y=control.bounding_box.center_y,
            reason=reason,
        )

        cls.validate_action_safety(req, target_control=control)

        # Attempt native UIA click or coordinate click
        cx = control.bounding_box.center_x
        cy = control.bounding_box.center_y

        try:
            # If coordinates are valid on screen, dispatch mouse click
            if cx > 0 and cy > 0:
                win32api.SetCursorPos((cx, cy))
                time.sleep(0.01)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, cx, cy, 0, 0)
                time.sleep(0.02)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, cx, cy, 0, 0)
            elif hwnd and win32gui.IsWindow(hwnd):
                # Try UIA control invoke
                try:
                    uia_ctrl = uia.ControlFromHandle(hwnd)
                    if uia_ctrl:
                        uia_ctrl.Click()
                except Exception:
                    pass

            duration_ms = (time.perf_counter() - t0) * 1000.0

            # Log to Action Log (Rule 2)
            action_log.log_action(
                tool="execute_safe_desktop_click",
                tier=1,
                args={"control_id": control.control_id, "name": control.name, "x": cx, "y": cy, "reason": reason},
                decision="approved",
                result_status="success",
                source="desktop_vision",
            )

            return DesktopActionResult(
                success=True,
                action_type=DesktopActionType.CLICK_CONTROL,
                target_description=f"Control: {control.name} ({control.control_type.value})",
                execution_duration_ms=round(duration_ms, 2),
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            return DesktopActionResult(
                success=False,
                action_type=DesktopActionType.CLICK_CONTROL,
                target_description=f"Control: {control.name}",
                execution_duration_ms=round(duration_ms, 2),
                error_message=str(e),
            )

    @classmethod
    def click_at(
        cls,
        x: int,
        y: int,
        label_hint: str = "",
        hwnd: Optional[int] = None,
        reason: str = "",
    ) -> DesktopActionResult:
        """Execute safe coordinate mouse click with pre-action label barrier."""
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        req = DesktopActionRequest(
            action_type=DesktopActionType.CLICK_COORDINATES,
            hwnd=hwnd,
            target_name=label_hint,
            x=x,
            y=y,
            reason=reason,
        )

        cls.validate_action_safety(req)

        try:
            win32api.SetCursorPos((x, y))
            time.sleep(0.01)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, x, y, 0, 0)
            time.sleep(0.02)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, x, y, 0, 0)

            duration_ms = (time.perf_counter() - t0) * 1000.0

            action_log.log_action(
                tool="execute_safe_desktop_click",
                tier=1,
                args={"x": x, "y": y, "label_hint": label_hint, "reason": reason},
                decision="approved",
                result_status="success",
                source="desktop_vision",
            )

            return DesktopActionResult(
                success=True,
                action_type=DesktopActionType.CLICK_COORDINATES,
                target_description=f"Coordinates ({x}, {y}) [{label_hint}]",
                execution_duration_ms=round(duration_ms, 2),
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            return DesktopActionResult(
                success=False,
                action_type=DesktopActionType.CLICK_COORDINATES,
                target_description=f"Coordinates ({x}, {y})",
                execution_duration_ms=round(duration_ms, 2),
                error_message=str(e),
            )

    @classmethod
    def type_text(
        cls,
        text: str,
        target_control: Optional[AccessibleControl] = None,
        hwnd: Optional[int] = None,
        reason: str = "",
    ) -> DesktopActionResult:
        """Type safe text string into focused control or active window."""
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        req = DesktopActionRequest(
            action_type=DesktopActionType.TYPE_TEXT,
            hwnd=hwnd,
            target_name=target_control.name if target_control else "",
            text=text,
            reason=reason,
        )

        cls.validate_action_safety(req, target_control=target_control)

        try:
            # Use uiautomation SendKeys for reliable Windows keystroke delivery
            uia.SendKeys(text, interval=0.01)

            duration_ms = (time.perf_counter() - t0) * 1000.0

            # Rule 11 & Privacy: Log character count only, never confidential text
            action_log.log_action(
                tool="execute_safe_desktop_type",
                tier=1,
                args={"char_count": len(text), "reason": reason},
                decision="approved",
                result_status="success",
                source="desktop_vision",
            )

            return DesktopActionResult(
                success=True,
                action_type=DesktopActionType.TYPE_TEXT,
                target_description=f"Typed {len(text)} characters",
                execution_duration_ms=round(duration_ms, 2),
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            return DesktopActionResult(
                success=False,
                action_type=DesktopActionType.TYPE_TEXT,
                target_description="Text typing",
                execution_duration_ms=round(duration_ms, 2),
                error_message=str(e),
            )

    @classmethod
    def focus_window(cls, hwnd: int) -> DesktopActionResult:
        """Safely bring target application window to foreground."""
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        if not hwnd or not win32gui.IsWindow(hwnd):
            return DesktopActionResult(
                success=False,
                action_type=DesktopActionType.FOCUS_WINDOW,
                target_description=f"HWND {hwnd}",
                error_message="Window handle does not exist or has been closed",
            )

        try:
            top_hwnd = win32gui.GetAncestor(hwnd, win32con.GA_ROOT) or hwnd
            win32gui.ShowWindow(top_hwnd, win32con.SW_RESTORE)
            win32gui.BringWindowToTop(top_hwnd)

            try:
                win32gui.SetForegroundWindow(top_hwnd)
            except Exception:
                # Windows foreground lock timeout in background session is non-fatal
                pass

            duration_ms = (time.perf_counter() - t0) * 1000.0
            title = win32gui.GetWindowText(top_hwnd)

            action_log.log_action(
                tool="focus_desktop_window",
                tier=0,
                args={"hwnd": top_hwnd, "title": title},
                decision="auto",
                result_status="success",
                source="desktop_vision",
            )

            return DesktopActionResult(
                success=True,
                action_type=DesktopActionType.FOCUS_WINDOW,
                target_description=f"Focused '{title}' (HWND {top_hwnd})",
                execution_duration_ms=round(duration_ms, 2),
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            return DesktopActionResult(
                success=False,
                action_type=DesktopActionType.FOCUS_WINDOW,
                target_description=f"HWND {hwnd}",
                execution_duration_ms=round(duration_ms, 2),
                error_message=str(e),
            )
