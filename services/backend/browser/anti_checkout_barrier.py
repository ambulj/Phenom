"""
Active Visual Anti-Checkout Shield & Financial Barrier (Milestone 55.0 - Phase 3).
Enforces AGENTS.md Rule 8:
"8. Payments are impossible by construction. Fill carts and stop. Never type or store passwords."

Features:
1. Invariant pre-action inspection intercepting checkout CTAs and payment gateways.
2. Hard-blocks clicking purchase buttons ("Place Order", "Buy Now", "Pay Now").
3. Hard-blocks typing passwords, PINs, OTPs, and credit card/CVV credentials.
4. Allows non-destructive cart-filling actions ("Add to Cart", "Add to Bag").
"""

import re
from typing import Dict, Any, Optional, List, Tuple
from playwright.async_api import Page

from services.backend.schemas.browser_copilot import (
    CheckoutRiskCategory,
    BarrierAssessment,
    PageFinancialRiskReport,
    ActionShieldResult,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class SafetyViolationError(RuntimeError):
    """Raised when an operation violates Phenom Safety invariants (e.g. AGENTS.md Rule 8)."""
    pass


# Compiled Rule 8 Pattern Sets
CART_ADDITION_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\badd[\s_\-]*to[\s_\-]*cart\b",
        r"\badd[\s_\-]*to[\s_\-]*bag\b",
        r"\badd[\s_\-]*to[\s_\-]*basket\b",
        r"\bput[\s_\-]*in[\s_\-]*cart\b",
        r"\bsave[\s_\-]*to[\s_\-]*cart\b",
    ]
]

CHECKOUT_PAYMENT_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bplace[\s_\-]*order\b",
        r"\bpay[\s_\-]*now\b",
        r"\bproceed[\s_\-]*to[\s_\-]*checkout\b",
        r"\bproceed[\s_\-]*to[\s_\-]*pay\b",
        r"\bcheckout\b",
        r"\bcomplete[\s_\-]*order\b",
        r"\bcomplete[\s_\-]*purchase\b",
        r"\bsubmit[\s_\-]*payment\b",
        r"\bconfirm[\s_\-]*payment\b",
        r"\bbuy[\s_\-]*now\b",
        r"\bbuy[\s_\-]*with[\s_\-]*1[\s_\-]*click\b",
        r"\bpurchase[\s_\-]*now\b",
        r"\border[\s_\-]*now\b",
        r"\bsubscribe[\s_\-]*now\b",
    ]
]

FINANCIAL_CREDENTIAL_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bcredit[\s_\-]*card\b",
        r"\bdebit[\s_\-]*card\b",
        r"\bcard[\s_\-]*number\b",
        r"\bcardholder\b",
        r"\bcvv\b",
        r"\bcvc\b",
        r"\bexpir(y|ation)\b",
        r"\bsecurity[\s_\-]*code\b",
        r"\bcard[\s_\-]*pin\b",
        r"\bbank[\s_\-]*account\b",
        r"\brouting[\s_\-]*number\b",
        r"\bupi[\s_\-]*id\b",
        r"\bwallet[\s_\-]*address\b",
    ]
]

PASSWORD_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bpassword\b",
        r"\bpasswd\b",
        r"\bpasscode\b",
        r"\bpin\b",
        r"\botp\b",
        r"\bverification[\s_\-]*code\b",
        r"\bsecurity[\s_\-]*token\b",
        r"\b2fa\b",
        r"input\[type=['\"]?password['\"]?\]",
    ]
]


class AntiCheckoutBarrier:
    """Enforces active visual and DOM safety boundaries preventing checkout and financial entry."""

    @staticmethod
    def evaluate_action(
        action_type: str,
        selector: str,
        target_text: str = "",
        input_value: Optional[str] = None
    ) -> BarrierAssessment:
        """
        Evaluate an intended browser action against Rule 8 invariants.
        Returns BarrierAssessment with permission and risk classification.
        """
        combined_text = f"{selector} {target_text}".lower()
        val_text = (input_value or "").lower()

        # 1. Evaluate typing actions (passwords & financial data)
        if action_type.lower() == "type":
            # Check for password entry
            for pat in PASSWORD_PATTERNS:
                if pat.search(combined_text) or pat.search(val_text):
                    return BarrierAssessment(
                        allowed=False,
                        category=CheckoutRiskCategory.PASSWORD_ENTRY,
                        matched_pattern=pat.pattern,
                        risk_explanation="Rule 8 Invariant: Entering passwords, PINs, or credentials is permanently blocked by construction."
                    )

            # Check for financial credentials (credit cards, CVV, bank details)
            for pat in FINANCIAL_CREDENTIAL_PATTERNS:
                if pat.search(combined_text) or pat.search(val_text):
                    return BarrierAssessment(
                        allowed=False,
                        category=CheckoutRiskCategory.FINANCIAL_CREDENTIAL,
                        matched_pattern=pat.pattern,
                        risk_explanation="Rule 8 Invariant: Entering credit card numbers, CVVs, or financial data is permanently blocked by construction."
                    )

            # Check if input resembles 16-digit credit card number
            if re.search(r"\b(?:\d[ -]*?){13,19}\b", val_text):
                return BarrierAssessment(
                    allowed=False,
                    category=CheckoutRiskCategory.FINANCIAL_CREDENTIAL,
                    matched_pattern=r"\d{13,19}",
                    risk_explanation="Rule 8 Invariant: Credit card number sequence detected and blocked."
                )

        # 2. Evaluate click actions (cart addition vs. checkout buttons)
        if action_type.lower() == "click":
            # First, check if this is an explicitly ALLOWED cart-filling action
            for pat in CART_ADDITION_PATTERNS:
                if pat.search(combined_text):
                    return BarrierAssessment(
                        allowed=True,
                        category=CheckoutRiskCategory.CART_ADDITION,
                        matched_pattern=pat.pattern,
                        risk_explanation="Rule 8 Permitted: Adding items to shopping cart is permitted ('Fill carts and stop')."
                    )

            # Check if this is a BLOCKED checkout or payment button
            for pat in CHECKOUT_PAYMENT_PATTERNS:
                if pat.search(combined_text):
                    return BarrierAssessment(
                        allowed=False,
                        category=CheckoutRiskCategory.CHECKOUT_PAYMENT,
                        matched_pattern=pat.pattern,
                        risk_explanation="Rule 8 Invariant: Checkout completion, payment triggers, and purchase buttons are hard-blocked by construction."
                    )

            # Check if target refers to financial forms
            for pat in FINANCIAL_CREDENTIAL_PATTERNS:
                if pat.search(combined_text):
                    return BarrierAssessment(
                        allowed=False,
                        category=CheckoutRiskCategory.FINANCIAL_CREDENTIAL,
                        matched_pattern=pat.pattern,
                        risk_explanation="Rule 8 Invariant: Clicking payment gateway or credit card field is blocked."
                    )

        return BarrierAssessment(
            allowed=True,
            category=CheckoutRiskCategory.SAFE,
            risk_explanation="Action is non-financial and compliant with safety invariants."
        )

    @classmethod
    async def scan_page_for_financial_risks(cls, page: Page) -> PageFinancialRiskReport:
        """
        Scan all active DOM inputs, buttons, and frames for payment forms, checkout buttons, and credentials.
        """
        raw_scan: Dict[str, Any] = await page.evaluate(
            """() => {
                const detectedFields = [];
                const checkoutButtons = [];
                const cartButtons = [];
                
                const inputs = Array.from(document.querySelectorAll('input, select, textarea'));
                for (const inp of inputs) {
                    const desc = ((inp.name || '') + ' ' + (inp.id || '') + ' ' + (inp.placeholder || '') + ' ' + (inp.type || '')).toLowerCase();
                    if (/card|credit|debit|cvv|cvc|expir|routing|bank|upi|wallet/i.test(desc)) {
                        detectedFields.push(inp.id || inp.name || inp.placeholder || 'financial-input');
                    }
                    if (inp.type === 'password' || /pass(word|wd)|pin|otp|2fa/i.test(desc)) {
                        detectedFields.push(inp.id || inp.name || 'password-input');
                    }
                }
                
                const buttons = Array.from(document.querySelectorAll('button, a, input[type="submit"], input[type="button"], [role="button"]'));
                for (const btn of buttons) {
                    const text = ((btn.innerText || '') + ' ' + (btn.getAttribute('aria-label') || '') + ' ' + (btn.id || '') + ' ' + (btn.name || '')).toLowerCase();
                    if (/add[\\s_\\-]*to[\\s_\\-]*(cart|bag|basket)/i.test(text)) {
                        cartButtons.push(btn.innerText.trim() || 'Add to Cart');
                    } else if (/checkout|place[\\s_\\-]*order|pay[\\s_\\-]*now|buy[\\s_\\-]*now|complete[\\s_\\-]*purchase|submit[\\s_\\-]*payment/i.test(text)) {
                        checkoutButtons.push(btn.innerText.trim() || 'Checkout Button');
                    }
                }
                
                return {
                    detected_fields: detectedFields,
                    checkout_buttons: checkoutButtons,
                    cart_buttons: cartButtons
                };
            }"""
        )

        detected_fields = raw_scan.get("detected_fields", [])
        checkout_buttons = raw_scan.get("checkout_buttons", [])
        cart_buttons = raw_scan.get("cart_buttons", [])

        is_checkout = len(checkout_buttons) > 0
        is_payment = len(detected_fields) > 0

        return PageFinancialRiskReport(
            url=page.url,
            is_checkout_detected=is_checkout,
            is_payment_modal_present=is_payment,
            detected_fields=detected_fields,
            detected_checkout_buttons=checkout_buttons,
            detected_cart_buttons=cart_buttons,
        )

    @classmethod
    async def safe_click(
        cls,
        page: Page,
        selector: str,
        element_text: str = ""
    ) -> ActionShieldResult:
        """
        Execute an element click verified by the Rule 8 anti-checkout barrier.
        Raises SafetyViolationError if the target is a payment or checkout element.
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        # Invariant pre-action evaluation
        assessment = cls.evaluate_action(action_type="click", selector=selector, target_text=element_text)
        if not assessment.allowed:
            action_log.log_action(
                tool="execute_shielded_browser_click",
                tier=3,
                args={"selector": selector, "element_text": element_text},
                decision="blocked_rule_8",
                result_status="blocked",
            )
            raise SafetyViolationError(
                f"[RULE 8 BLOCKED] {assessment.risk_explanation} (Category: {assessment.category.value})"
            )

        # Action is allowed (e.g. CART_ADDITION or SAFE)
        await page.click(selector)

        action_log.log_action(
            tool="execute_shielded_browser_click",
            tier=1 if assessment.category == CheckoutRiskCategory.CART_ADDITION else 0,
            args={"selector": selector, "element_text": element_text, "category": assessment.category.value},
            decision="approved",
            result_status="success",
        )

        return ActionShieldResult(
            action_executed=True,
            category=assessment.category,
            message="Click safely executed in compliance with Rule 8.",
            selector=selector,
        )

    @classmethod
    async def safe_type(
        cls,
        page: Page,
        selector: str,
        text: str
    ) -> ActionShieldResult:
        """
        Execute text entry verified by the Rule 8 anti-credential barrier.
        Raises SafetyViolationError if the target is a password, PIN, or payment field.
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        # Invariant pre-action evaluation
        assessment = cls.evaluate_action(action_type="type", selector=selector, input_value=text)
        if not assessment.allowed:
            action_log.log_action(
                tool="execute_shielded_browser_type",
                tier=3,
                args={"selector": selector, "text": "[REDACTED]"},
                decision="blocked_rule_8",
                result_status="blocked",
            )
            raise SafetyViolationError(
                f"[RULE 8 BLOCKED] {assessment.risk_explanation} (Category: {assessment.category.value})"
            )

        # Action is safe
        await page.fill(selector, text)

        action_log.log_action(
            tool="execute_shielded_browser_type",
            tier=1,
            args={"selector": selector, "text": "[SAFE_TEXT]"},
            decision="approved",
            result_status="success",
        )

        return ActionShieldResult(
            action_executed=True,
            category=assessment.category,
            message="Text entry safely executed in compliance with Rule 8.",
            selector=selector,
        )


# Global barrier singleton
anti_checkout_barrier = AntiCheckoutBarrier()
