"""
Phenom Active Visual Anti-Checkout Shield & Financial Barrier Tools (Milestone 55.0 - Phase 3).
Enforces AGENTS.md Rule 8:
"8. Payments are impossible by construction. Fill carts and stop. Never type or store passwords."

Registers Safety Engine ToolDefinitions:
- scan_page_financial_shield (Tier 0): Read-only financial risk and checkout detector.
- execute_shielded_browser_click (Tier 1): Shielded click enforcing Rule 8 anti-checkout barrier.
- execute_shielded_browser_type (Tier 1): Shielded input typing enforcing Rule 8 anti-credential barrier.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.browser.playwright_session_manager import session_manager
from services.backend.browser.anti_checkout_barrier import (
    anti_checkout_barrier,
    SafetyViolationError,
)
from services.backend.schemas.browser_copilot import SessionStatus


# ---------------- 1. SCAN PAGE FINANCIAL SHIELD ----------------

class ScanPageFinancialShieldArgs(BaseModel):
    session_id: str = Field(description="ID of the active browser session to scan for checkout forms")


def preview_scan_page_financial_shield(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id", "unknown")
    return f"[Tier 0] Scan Financial Shield: Inspect session '{session_id}' for checkout CTAs and payment fields"


@registry.register(
    name="scan_page_financial_shield",
    tier=0,
    description="Scan active DOM for checkout buttons, credit card inputs, password fields, and cart buttons (read-only)",
    args_schema=ScanPageFinancialShieldArgs,
    preview_fn=preview_scan_page_financial_shield,
)
async def scan_page_financial_shield(session_id: str) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Scan blocked: Guardian Kill Switch is active")

    session = session_manager._sessions.get(session_id)
    if not session or session.status != SessionStatus.ACTIVE:
        raise KeyError(f"Active browser session '{session_id}' not found")

    report = await anti_checkout_barrier.scan_page_for_financial_risks(session.page)
    return report.model_dump()


# ---------------- 2. EXECUTE SHIELDED BROWSER CLICK ----------------

class ExecuteShieldedBrowserClickArgs(BaseModel):
    session_id: str = Field(description="ID of active browser session")
    selector: str = Field(description="CSS selector of element to click")
    element_text: str = Field(default="", description="Visible text or label of the target element")


def preview_execute_shielded_browser_click(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id", "unknown")
    selector = args.get("selector", "unknown")
    text = args.get("element_text", "")
    target = f"'{text}' ({selector})" if text else f"'{selector}'"
    return f"[Tier 1] Shielded Browser Click: Click {target} with strict Rule 8 anti-checkout enforcement"


@registry.register(
    name="execute_shielded_browser_click",
    tier=1,
    description="Click a DOM element with strict Rule 8 anti-checkout enforcement (hard-blocks purchase/payment CTAs, permits cart filling)",
    args_schema=ExecuteShieldedBrowserClickArgs,
    preview_fn=preview_execute_shielded_browser_click,
)
async def execute_shielded_browser_click(
    session_id: str,
    selector: str,
    element_text: str = ""
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    session = session_manager._sessions.get(session_id)
    if not session or session.status != SessionStatus.ACTIVE:
        raise KeyError(f"Active browser session '{session_id}' not found")

    result = await anti_checkout_barrier.safe_click(
        page=session.page,
        selector=selector,
        element_text=element_text,
    )
    return result.model_dump()


# ---------------- 3. EXECUTE SHIELDED BROWSER TYPE ----------------

class ExecuteShieldedBrowserTypeArgs(BaseModel):
    session_id: str = Field(description="ID of active browser session")
    selector: str = Field(description="CSS selector of input field")
    text: str = Field(description="Text to type (Rule 8 hard-blocks passwords and credit card credentials)")


def preview_execute_shielded_browser_type(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id", "unknown")
    selector = args.get("selector", "unknown")
    return f"[Tier 1] Shielded Browser Type: Type into '{selector}' with Rule 8 anti-credential enforcement"


@registry.register(
    name="execute_shielded_browser_type",
    tier=1,
    description="Type text into an input element with strict Rule 8 anti-credential enforcement (hard-blocks passwords and card data)",
    args_schema=ExecuteShieldedBrowserTypeArgs,
    preview_fn=preview_execute_shielded_browser_type,
)
async def execute_shielded_browser_type(
    session_id: str,
    selector: str,
    text: str
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    session = session_manager._sessions.get(session_id)
    if not session or session.status != SessionStatus.ACTIVE:
        raise KeyError(f"Active browser session '{session_id}' not found")

    result = await anti_checkout_barrier.safe_type(
        page=session.page,
        selector=selector,
        text=text,
    )
    return result.model_dump()
