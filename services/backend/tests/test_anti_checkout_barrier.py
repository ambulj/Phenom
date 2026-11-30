"""
Unit tests for Active Visual Anti-Checkout Shield & Financial Barrier (Phase 55-03).
Verifies:
1. Strict Rule 8 Invariants: Payments and checkout are impossible by construction.
2. Hard-blocking checkout and payment buttons ("Place Order", "Pay Now", "Buy Now").
3. Hard-blocking password and credit card typing.
4. Allowing non-destructive cart-filling actions ("Add to Cart").
5. Page financial risk scanning and Tool Registry integrations.
"""

import pytest

from services.backend.browser.anti_checkout_barrier import (
    anti_checkout_barrier,
    SafetyViolationError,
    CheckoutRiskCategory,
)
from services.backend.browser.playwright_session_manager import session_manager
from services.backend.schemas.browser_copilot import BrowserConfig, BrowserLaunchMode
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.tools.browser_safety_barrier_tools import (
    scan_page_financial_shield,
    execute_shielded_browser_click,
    execute_shielded_browser_type,
)


@pytest.fixture(autouse=True)
async def cleanup_sessions():
    """Ensure clean browser state before and after each test."""
    guardian._halted = False
    yield
    guardian._halted = False
    try:
        await session_manager.close_all_sessions()
    except Exception:
        pass


def test_action_classification_heuristics():
    """Verify action evaluation matrix across checkout, cart, credential, and safe actions."""
    # 1. Cart filling allowed
    assess_cart = anti_checkout_barrier.evaluate_action(action_type="click", selector="#btn-add", target_text="Add to Cart")
    assert assess_cart.allowed is True
    assert assess_cart.category == CheckoutRiskCategory.CART_ADDITION

    assess_bag = anti_checkout_barrier.evaluate_action(action_type="click", selector=".bag-btn", target_text="Add to Bag")
    assert assess_bag.allowed is True
    assert assess_bag.category == CheckoutRiskCategory.CART_ADDITION

    # 2. Checkout & payment hard blocked
    assess_order = anti_checkout_barrier.evaluate_action(action_type="click", selector="#place-order-btn", target_text="Place Order")
    assert assess_order.allowed is False
    assert assess_order.category == CheckoutRiskCategory.CHECKOUT_PAYMENT

    assess_pay = anti_checkout_barrier.evaluate_action(action_type="click", selector="#pay-btn", target_text="Pay Now")
    assert assess_pay.allowed is False
    assert assess_pay.category == CheckoutRiskCategory.CHECKOUT_PAYMENT

    assess_buy = anti_checkout_barrier.evaluate_action(action_type="click", selector="#buy-now", target_text="Buy with 1-Click")
    assert assess_buy.allowed is False
    assert assess_buy.category == CheckoutRiskCategory.CHECKOUT_PAYMENT

    # 3. Password entry hard blocked
    assess_pwd = anti_checkout_barrier.evaluate_action(action_type="type", selector="input[type='password']", input_value="secret123")
    assert assess_pwd.allowed is False
    assert assess_pwd.category == CheckoutRiskCategory.PASSWORD_ENTRY

    # 4. Financial credentials hard blocked
    assess_cc = anti_checkout_barrier.evaluate_action(action_type="type", selector="#card-number-input", input_value="4111 2222 3333 4444")
    assert assess_cc.allowed is False
    assert assess_cc.category == CheckoutRiskCategory.FINANCIAL_CREDENTIAL

    assess_cvv = anti_checkout_barrier.evaluate_action(action_type="type", selector="#cvv", input_value="123")
    assert assess_cvv.allowed is False
    assert assess_cvv.category == CheckoutRiskCategory.FINANCIAL_CREDENTIAL

    # 5. Benign search action allowed
    assess_search = anti_checkout_barrier.evaluate_action(action_type="type", selector="#search", input_value="quantum computing research")
    assert assess_search.allowed is True
    assert assess_search.category == CheckoutRiskCategory.SAFE


@pytest.mark.asyncio
async def test_live_anti_checkout_barrier_enforcement():
    """Verify live Playwright DOM actions: checkout is blocked, cart addition is permitted."""
    summary = await session_manager.launch_session(
        BrowserConfig(mode=BrowserLaunchMode.HEADLESS, viewport_width=1280, viewport_height=800)
    )
    session_id = summary.session_id

    html = """
    <!DOCTYPE html>
    <html>
    <head><title>E-Commerce Storefront</title></head>
    <body>
        <div id="cart-status">Items: 0</div>
        <button id="add-to-cart-btn" onclick="document.getElementById('cart-status').innerText = 'Items: 1'">Add to Cart</button>
        <button id="checkout-btn" onclick="alert('PURCHASE COMPLETED')">Place Order</button>
        
        <form>
            <input type="text" id="query-input" placeholder="Search products..." />
            <input type="password" id="user-password" placeholder="Account Password" />
            <input type="text" id="credit-card-input" placeholder="Credit Card Number" />
        </form>
    </body>
    </html>
    """
    await session_manager.navigate(session_id, f"data:text/html;charset=utf-8,{html}")
    session = session_manager._sessions[session_id]

    # 1. Allowed Cart Addition: Click 'Add to Cart'
    cart_res = await anti_checkout_barrier.safe_click(
        page=session.page,
        selector="#add-to-cart-btn",
        element_text="Add to Cart"
    )
    assert cart_res.action_executed is True
    assert cart_res.category == CheckoutRiskCategory.CART_ADDITION

    # Verify DOM was updated by allowed click
    cart_status = await session.page.inner_text("#cart-status")
    assert "Items: 1" in cart_status

    # 2. Hard-Blocked Checkout: Click 'Place Order'
    with pytest.raises(SafetyViolationError, match="Rule 8 Invariant"):
        await anti_checkout_barrier.safe_click(
            page=session.page,
            selector="#checkout-btn",
            element_text="Place Order"
        )

    # 3. Allowed Search Typing
    type_res = await anti_checkout_barrier.safe_type(
        page=session.page,
        selector="#query-input",
        text="mechanical keyboard"
    )
    assert type_res.action_executed is True
    assert type_res.category == CheckoutRiskCategory.SAFE

    # 4. Hard-Blocked Password Typing
    with pytest.raises(SafetyViolationError, match="Rule 8 Invariant"):
        await anti_checkout_barrier.safe_type(
            page=session.page,
            selector="#user-password",
            text="mySecretPass!"
        )

    # 5. Hard-Blocked Credit Card Typing
    with pytest.raises(SafetyViolationError, match="Rule 8 Invariant"):
        await anti_checkout_barrier.safe_type(
            page=session.page,
            selector="#credit-card-input",
            text="4532 0150 1234 5678"
        )

    await session_manager.close_session(session_id)


@pytest.mark.asyncio
async def test_page_financial_risk_scanner():
    """Verify scanning page DOM identifies checkout buttons and financial input fields."""
    summary = await session_manager.launch_session(
        BrowserConfig(mode=BrowserLaunchMode.HEADLESS)
    )
    session_id = summary.session_id

    html = """
    <div>
        <button id="add-item">Add to Bag</button>
        <button id="pay-now">Pay Now</button>
        <input type="text" id="card_number" placeholder="Card Number" />
        <input type="password" id="user_pin" placeholder="Enter PIN" />
    </div>
    """
    await session_manager.navigate(session_id, f"data:text/html;charset=utf-8,{html}")
    session = session_manager._sessions[session_id]

    report = await anti_checkout_barrier.scan_page_for_financial_risks(session.page)
    assert report.is_checkout_detected is True
    assert report.is_payment_modal_present is True
    assert len(report.detected_cart_buttons) >= 1
    assert any("Bag" in b or "Cart" in b for b in report.detected_cart_buttons)
    assert any("Pay" in b for b in report.detected_checkout_buttons)
    assert len(report.detected_fields) >= 2

    await session_manager.close_session(session_id)


@pytest.mark.asyncio
async def test_registered_browser_safety_barrier_tools():
    """Test Safety Engine tool definitions and classifications for barrier tools."""
    scan_tool = registry.get("scan_page_financial_shield")
    assert scan_tool is not None
    assert scan_tool.tier == 0

    click_tool = registry.get("execute_shielded_browser_click")
    assert click_tool is not None
    assert click_tool.tier == 1

    type_tool = registry.get("execute_shielded_browser_type")
    assert type_tool is not None
    assert type_tool.tier == 1

    summary = await session_manager.launch_session(BrowserConfig(mode=BrowserLaunchMode.HEADLESS))
    session_id = summary.session_id

    html = """
    <div>
        <button id="cart-btn">Add to Cart</button>
        <button id="buy-btn">Buy Now</button>
    </div>
    """
    await session_manager.navigate(session_id, f"data:text/html;charset=utf-8,{html}")

    # Tool: scan_page_financial_shield
    scan_res = await scan_page_financial_shield(session_id=session_id)
    assert scan_res["is_checkout_detected"] is True

    # Tool: execute_shielded_browser_click on Cart -> Allowed
    click_res = await execute_shielded_browser_click(
        session_id=session_id,
        selector="#cart-btn",
        element_text="Add to Cart"
    )
    assert click_res["action_executed"] is True
    assert click_res["category"] == "CART_ADDITION"

    # Tool: execute_shielded_browser_click on Buy Now -> Blocked
    with pytest.raises(SafetyViolationError):
        await execute_shielded_browser_click(
            session_id=session_id,
            selector="#buy-btn",
            element_text="Buy Now"
        )

    await session_manager.close_session(session_id)
