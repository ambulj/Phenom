"""
Unit & Integration Tests for Safe Native Desktop Action Dispatcher & Rule 8 Barrier (Phase 56-03).
Verifies hard-blocking purchase CTAs, credential entry prevention, permitted cart actions, and tool registry.
"""

import pytest
import tkinter as tk
from typing import Generator

from services.backend.schemas.desktop_vision import (
    DesktopActionType,
    DesktopActionRequest,
    AccessibleControl,
    UIABoundingBox,
    UIAControlType,
)
from services.backend.vision.safe_desktop_actor import (
    SafeDesktopActor,
    SafetyViolationError,
)
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.desktop_action_tools  # Ensure tools are registered


@pytest.fixture
def mock_desktop_window() -> Generator[tk.Tk, None, None]:
    """Temporary real window for window focus testing."""
    root = tk.Tk()
    root.title("Phenom Safe Action Fixture")
    root.geometry("300x200+100+100")
    root.update()
    yield root
    try:
        root.destroy()
    except Exception:
        pass


def test_rule8_purchase_cta_hard_blocked():
    """Verify Rule 8 barrier hard-blocks any purchase CTA on desktop controls."""
    blocked_labels = [
        "Place Order",
        "Place your order",
        "Buy Now",
        "Pay Now",
        "Complete Purchase",
        "Confirm Order",
        "Authorize Payment",
        "Proceed to Checkout",
        "Subscribe",
        "Pay with Credit Card",
    ]

    for label in blocked_labels:
        ctrl = AccessibleControl(
            control_id=f"btn_{label}",
            name=label,
            automation_id=f"btn_{label}",
            class_name="Button",
            control_type=UIAControlType.BUTTON,
            bounding_box=UIABoundingBox(left=100, top=100, right=200, bottom=150, width=100, height=50, center_x=150, center_y=125),
        )

        with pytest.raises(SafetyViolationError, match="Rule 8 Violation"):
            SafeDesktopActor.click_control(ctrl, reason="Automated purchase attempt")

        with pytest.raises(SafetyViolationError, match="Rule 8 Violation"):
            SafeDesktopActor.click_at(150, 125, label_hint=label, reason="Coordinate click purchase attempt")


def test_rule8_permitted_cart_additions():
    """Verify Rule 8 explicitly permits adding to cart ('Fill carts and stop')."""
    permitted_labels = [
        "Add to Cart",
        "Add to Bag",
        "Add to Basket",
        "Save for Later",
    ]

    for label in permitted_labels:
        req = DesktopActionRequest(
            action_type=DesktopActionType.CLICK_CONTROL,
            target_name=label,
            reason="Fill cart",
        )
        # Should not raise SafetyViolationError
        SafeDesktopActor.validate_action_safety(req)


def test_rule8_password_credential_typing_blocked():
    """Verify Rule 8 barrier prevents typing into password and PIN fields."""
    sensitive_targets = [
        "User Password",
        "Account Passwd",
        "Card PIN",
        "Security Code (CVV)",
        "Credit Card Number",
    ]

    for target in sensitive_targets:
        ctrl = AccessibleControl(
            control_id="txt_sec",
            name=target,
            automation_id=target,
            class_name="Edit",
            control_type=UIAControlType.EDIT,
            bounding_box=UIABoundingBox(),
        )

        with pytest.raises(SafetyViolationError, match="Rule 8 Violation"):
            SafeDesktopActor.type_text("SecretPass123!", target_control=ctrl, reason="Typing password")


def test_safe_typing_and_focus(mock_desktop_window):
    """Verify normal text typing and window focus dispatch succeed."""
    # Safe text validation
    req = DesktopActionRequest(
        action_type=DesktopActionType.TYPE_TEXT,
        target_name="Search Notes",
        text="quantum computing",
        reason="Search query",
    )
    SafeDesktopActor.validate_action_safety(req)

    # Focus window
    hwnd = mock_desktop_window.winfo_id()
    result = SafeDesktopActor.focus_window(hwnd)
    assert result.success is True
    assert result.action_type == DesktopActionType.FOCUS_WINDOW


def test_registered_action_tools():
    """Verify desktop action tools and their risk tier classifications."""
    expected_tools = [
        ("execute_safe_desktop_click", 1),
        ("execute_safe_desktop_type", 1),
        ("focus_desktop_window", 0),
    ]

    for tool_name, expected_tier in expected_tools:
        tool_def = registry.get(tool_name)
        assert tool_def is not None, f"Tool {tool_name} not registered"
        assert tool_def.tier == expected_tier, f"Tool {tool_name} tier is {tool_def.tier}, expected {expected_tier}"
        assert tool_def.preview_fn is not None


@pytest.mark.asyncio
async def test_tool_guardian_halt():
    """Verify all action tools immediately abort when Guardian is halted."""
    guardian._halted = True
    try:
        click_tool = registry.get("execute_safe_desktop_click")
        type_tool = registry.get("execute_safe_desktop_type")
        focus_tool = registry.get("focus_desktop_window")

        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await click_tool.handler_fn(x=100, y=100, target_name="Safe Button")

        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await type_tool.handler_fn(text="Hello", target_name="Search Box")

        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await focus_tool.handler_fn(hwnd=12345)
    finally:
        guardian.resume()
