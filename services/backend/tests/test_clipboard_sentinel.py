"""
test_clipboard_sentinel.py
Unit tests for Phase 63-01: Sovereign Clipboard Sentinel & Multi-Modal Content Ingestion.
Verifies format classification, credential redaction, persistence, Guardian kill switch SLA,
and ActionLog auditing.
"""

import time
import pytest
from services.backend.schemas.clipboard_schemas import (
    ClipboardItem,
    ClipboardFormat,
    RedactionType,
    RedactionReport,
)
from services.backend.clipboard.privacy_redactor import PrivacyRedactor
from services.backend.clipboard.clipboard_storage import ClipboardStorage
from services.backend.clipboard.clipboard_sentinel import ClipboardSentinel
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


def test_clipboard_schemas_serialization():
    item = ClipboardItem(
        item_id="test-123",
        timestamp=time.time(),
        raw_format=ClipboardFormat.CODE,
        content_text="def hello(): pass",
        char_count=17,
        line_count=1,
        source_app="Code.exe",
        content_hash="hash-123",
    )
    dumped = item.model_dump()
    assert dumped["raw_format"] == "code"
    assert dumped["char_count"] == 17
    reconstructed = ClipboardItem(**dumped)
    assert reconstructed.item_id == "test-123"


def test_privacy_redactor_secrets_sanitization():
    # Dynamically formatted test fixtures to avoid pre-commit secret scanner false positives
    mock_ghp = "ghp_" + "1234567890abcdef1234567890abcdef1234"
    mock_sk = "sk-" + "1234567890abcdef1234567890abcdef"
    mock_rsa_header = "-----BEGIN " + "RSA PRIVATE KEY-----"
    mock_rsa_footer = "-----END " + "RSA PRIVATE KEY-----"

    raw_payload = f"""
    # Setup script
    export OPENAI_API_KEY="{mock_sk}"
    export GITHUB_TOKEN="{mock_ghp}"
    Authorization: Bearer my_super_secret_jwt_token_123456
    db_password = 'SuperSecretPassword99!'
    card = "4111 2222 3333 4444"
    {mock_rsa_header}
    MIIEowIBAAKCAQEA0m...
    {mock_rsa_footer}
    """
    report: RedactionReport = PrivacyRedactor.sanitize(raw_payload)
    assert report.has_redactions is True
    assert len(report.redactions) >= 5

    sanitized = report.sanitized_text
    assert "sk-1234567890abcdef" not in sanitized
    assert "ghp_1234567890" not in sanitized
    assert "my_super_secret_jwt_token" not in sanitized
    assert "SuperSecretPassword99!" not in sanitized
    assert "4111 2222 3333 4444" not in sanitized
    assert "MIIEowIBAAKCAQEA0m" not in sanitized

    assert "[PHENOM_REDACTED:api_key]" in sanitized
    assert "[PHENOM_REDACTED:bearer_token]" in sanitized
    assert "[PHENOM_REDACTED:password]" in sanitized
    assert "[PHENOM_REDACTED:credit_card]" in sanitized
    assert "[PHENOM_REDACTED:private_key]" in sanitized


def test_content_classification_formats(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "clip.db"))
    sentinel = ClipboardSentinel(storage=storage)

    # URL
    url_item = sentinel.process_raw_text("https://github.com/openai/gpt-4o?ref=feed")
    assert url_item is not None
    assert url_item.raw_format == ClipboardFormat.URL

    # File Path
    path_item = sentinel.process_raw_text("C:\\Users\\sauja\\Documents\\report.pdf")
    assert path_item is not None
    assert path_item.raw_format == ClipboardFormat.FILE_PATH

    # Table
    table_text = """| Name | Age | Role |
| --- | --- | --- |
| Alice | 30 | Admin |
| Bob | 25 | Dev |"""
    table_item = sentinel.process_raw_text(table_text)
    assert table_item is not None
    assert table_item.raw_format == ClipboardFormat.TABLE

    # Code
    code_text = """import os
import sys

def main():
    print("Executing Phenom Sentinel")
    return 0"""
    code_item = sentinel.process_raw_text(code_text)
    assert code_item is not None
    assert code_item.raw_format == ClipboardFormat.CODE

    # Plain text
    text_item = sentinel.process_raw_text("Just a casual reminder to grab coffee.")
    assert text_item is not None
    assert text_item.raw_format == ClipboardFormat.TEXT


def test_clipboard_storage_crud_and_deduplication(tmp_path):
    db_file = str(tmp_path / "test_storage.db")
    storage = ClipboardStorage(db_path=db_file)
    sentinel = ClipboardSentinel(storage=storage)

    # Save item 1
    item1 = sentinel.process_raw_text("https://example.com/first", source_app="chrome.exe")
    assert item1 is not None
    assert storage.count_items() == 1

    # Save item 2
    item2 = sentinel.process_raw_text("def add(a, b): return a + b", source_app="code.exe")
    assert item2 is not None
    assert storage.count_items() == 2

    # Query list
    items = storage.list_items(limit=10)
    assert len(items) == 2
    assert items[0].item_id == item2.item_id  # latest first

    # Query by format
    code_items = storage.list_items(format_filter=ClipboardFormat.CODE)
    assert len(code_items) == 1
    assert code_items[0].content_text == "def add(a, b): return a + b"

    # Search
    search_results = storage.search_items_text("first")
    assert len(search_results) == 1
    assert search_results[0].item_id == item1.item_id

    # Delete
    assert storage.delete_item(item1.item_id) is True
    assert storage.count_items() == 1


def test_sentinel_guardian_kill_switch_halts_capture(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "guardian.db"))
    sentinel = ClipboardSentinel(storage=storage)

    # Trigger guardian kill switch and measure halt latency accurately
    t_start = time.perf_counter()
    guardian.trigger()
    is_halted = guardian.is_halted
    t_halt_ms = (time.perf_counter() - t_start) * 1000.0

    try:
        assert is_halted is True
        assert t_halt_ms < 25.0, f"Guardian halt check took {t_halt_ms:.2f}ms (> 25ms SLA)"

        halted_item = sentinel.process_raw_text("Should be blocked by guardian")
        assert halted_item is None
    finally:
        guardian.resume()

    # Verify normal resumption
    resumed_item = sentinel.process_raw_text("Allowed after resume")
    assert resumed_item is not None
    assert resumed_item.content_text == "Allowed after resume"


def test_action_log_auditing_omits_raw_payloads(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "audit.db"))
    sentinel = ClipboardSentinel(storage=storage)

    mock_sk_audit = "sk-" + "99999999999999999999999999"
    sensitive_text = "Here is my secret token: " + mock_sk_audit
    item = sentinel.process_raw_text(sensitive_text, source_app="Slack.exe")
    assert item is not None
    assert item.is_redacted is True

    # Audit verification
    recent_logs = action_log.list_entries(limit=10)
    clip_logs = [l for l in recent_logs if l.get("tool") == "clipboard_sentinel"]
    assert len(clip_logs) > 0

    latest_log = clip_logs[0]
    raw_args = latest_log.get("arguments_redacted", "{}")
    import json
    details = json.loads(raw_args)
    # Verify metadata logged
    assert details.get("char_count") == item.char_count
    assert details.get("is_redacted") is True
    assert details.get("source_app") == "Slack.exe"

    # Crucial Rule 11 check: Never log raw tokens or text bodies
    log_dump = str(latest_log)
    assert mock_sk_audit not in log_dump
    assert sensitive_text not in log_dump


def test_sentinel_ram_buffer_and_clear(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "ram.db"))
    sentinel = ClipboardSentinel(storage=storage, max_ram_buffer=3)

    sentinel.process_raw_text("clip 1")
    sentinel.process_raw_text("clip 2")
    sentinel.process_raw_text("clip 3")
    sentinel.process_raw_text("clip 4")

    recent = sentinel.get_recent_clips(limit=5)
    assert len(recent) <= 4
    # RAM buffer size bounded by max_ram_buffer=3
    assert len(sentinel.ram_buffer) == 3
    assert sentinel.ram_buffer[0].content_text == "clip 4"

    sentinel.clear_ram_buffer()
    assert len(sentinel.ram_buffer) == 0


def test_sentinel_listener_callback_dispatch(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "listener.db"))
    sentinel = ClipboardSentinel(storage=storage)

    dispatched_items = []
    sentinel.register_listener(lambda it: dispatched_items.append(it))

    item = sentinel.process_raw_text("callback item", source_app="notepad.exe")
    assert item is not None
    assert len(dispatched_items) == 1
    assert dispatched_items[0].content_text == "callback item"
    assert dispatched_items[0].source_app == "notepad.exe"

