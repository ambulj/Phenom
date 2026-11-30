"""
Unit & Integration Tests for Encrypted Clipboard History & Credential Redactor (Phase 57-01).
Tests credential masking, content type detection, SQLCipher persistence, and Tier 0/1 tools.
"""

import time
import pytest
from typing import Generator

from services.backend.schemas.context_interop import (
    ClipboardContentType,
    ClipboardItem,
    ClipboardHistoryResult,
)
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.clipboard_tools  # Ensure registered


@pytest.fixture(autouse=True)
def clean_clipboard_history():
    """Ensure clean clipboard history before each test."""
    manager = ClipboardHistoryManager.get_instance()
    manager.clear_history()
    yield
    manager.clear_history()


def test_redact_credentials():
    """Verify Rule 8 & 11 automated credential detection and masking."""
    # 1. API Key
    raw_api = "Please use my key sk-abc1234567890def1234567890 to authenticate"
    redacted_api, was_redacted = ClipboardHistoryManager.redact_credentials(raw_api)
    assert was_redacted is True
    assert "sk-abc" not in redacted_api
    assert "[REDACTED_API_KEY]" in redacted_api

    # 2. Bearer Token
    raw_bearer = "Authorization: Bearer mySecretToken1234567890abc"
    redacted_bearer, was_redacted = ClipboardHistoryManager.redact_credentials(raw_bearer)
    assert was_redacted is True
    assert "mySecretToken" not in redacted_bearer
    assert "Bearer [REDACTED_TOKEN]" in redacted_bearer

    # 3. Password / Secret
    raw_pwd = "DB config: password: MySuperSecretPassword123!"
    redacted_pwd, was_redacted = ClipboardHistoryManager.redact_credentials(raw_pwd)
    assert was_redacted is True
    assert "MySuperSecretPassword123!" not in redacted_pwd
    assert "[REDACTED_PASSWORD]" in redacted_pwd

    # 4. Credit Card
    raw_cc = "Payment card: 4532-1122-3344-5566 for testing"
    redacted_cc, was_redacted = ClipboardHistoryManager.redact_credentials(raw_cc)
    assert was_redacted is True
    assert "4532" not in redacted_cc
    assert "[REDACTED_CREDIT_CARD]" in redacted_cc

    # 5. Clean benign text
    raw_clean = "This is a benign note about quantum entanglement."
    redacted_clean, was_redacted = ClipboardHistoryManager.redact_credentials(raw_clean)
    assert was_redacted is False
    assert redacted_clean == raw_clean


def test_detect_content_type():
    """Verify content type heuristic classifier."""
    # JSON
    assert ClipboardHistoryManager.detect_content_type('{"project": "Phenom", "milestone": 57}') == ClipboardContentType.JSON
    assert ClipboardHistoryManager.detect_content_type('[1, 2, 3, 4]') == ClipboardContentType.JSON

    # URL
    assert ClipboardHistoryManager.detect_content_type('https://github.com/saujanya/phenom') == ClipboardContentType.URL

    # CSV
    csv_text = "id,name,role\n1,alice,admin\n2,bob,operator"
    assert ClipboardHistoryManager.detect_content_type(csv_text) == ClipboardContentType.CSV

    # Markdown
    md_text = "# Executive Summary\n- Item A\n- Item B"
    assert ClipboardHistoryManager.detect_content_type(md_text) == ClipboardContentType.MARKDOWN

    # Code
    code_text = "def compute_delta(x, y):\n    return x - y"
    assert ClipboardHistoryManager.detect_content_type(code_text) == ClipboardContentType.CODE

    # Plain Text
    assert ClipboardHistoryManager.detect_content_type("Just a simple regular sentence.") == ClipboardContentType.TEXT


def test_record_and_query_history():
    """Verify recording items to encrypted database and querying with filters."""
    manager = ClipboardHistoryManager.get_instance()

    # Record 3 distinct items
    item1 = manager.record_clipboard_content('{"status": "ok"}', source_app="Terminal")
    assert item1 is not None
    assert item1.content_type == ClipboardContentType.JSON

    item2 = manager.record_clipboard_content('Important note with password: SuperSecretValue!', source_app="Browser")
    assert item2 is not None
    assert item2.is_redacted is True
    assert "SuperSecretValue" not in item2.content

    item3 = manager.record_clipboard_content('https://anthropic.com/claude', source_app="Browser")
    assert item3 is not None
    assert item3.content_type == ClipboardContentType.URL

    # Query all
    history = manager.get_history(limit=10)
    assert len(history) == 3

    # Query by content type
    json_history = manager.get_history(content_type=ClipboardContentType.JSON)
    assert len(json_history) == 1
    assert json_history[0].content_type == ClipboardContentType.JSON

    # Query by search substring
    search_history = manager.get_history(search_query="Important note")
    assert len(search_history) == 1
    assert search_history[0].is_redacted is True


def test_registered_clipboard_tools():
    """Verify clipboard tools are registered in ToolRegistry with correct tiers."""
    expected_tools = [
        ("get_clipboard_history", 0),
        ("set_system_clipboard", 1),
        ("clear_clipboard_history", 1),
    ]

    for tool_name, expected_tier in expected_tools:
        tool_def = registry.get(tool_name)
        assert tool_def is not None, f"Tool {tool_name} not found in registry"
        assert tool_def.tier == expected_tier
        assert tool_def.preview_fn is not None


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution succeeds and respects Guardian halt."""
    get_tool = registry.get("get_clipboard_history")
    set_tool = registry.get("set_system_clipboard")
    clear_tool = registry.get("clear_clipboard_history")

    # Set clipboard via tool
    res_set = await set_tool.handler_fn(text="Phenom Interop Tool Test")
    assert res_set["status"] == "success"

    # Query via tool
    res_get = await get_tool.handler_fn(limit=5)
    assert res_get["status"] == "success"
    assert res_get["result"]["total_count"] >= 1

    # Clear via tool
    res_clear = await clear_tool.handler_fn()
    assert res_clear["status"] == "success"
    assert res_clear["deleted_count"] >= 1

    # Guardian halted state
    guardian._halted = True
    try:
        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await get_tool.handler_fn()

        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await set_tool.handler_fn(text="Blocked Copy")

        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await clear_tool.handler_fn()
    finally:
        guardian.resume()
