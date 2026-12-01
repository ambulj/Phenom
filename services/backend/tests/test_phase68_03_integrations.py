"""
Phase 68-03: Hardened Gmail/Calendar Preview, Vault Sync, Visible Playwright & Briefings Tests
Covers REQ-6803-1, REQ-6803-2, REQ-6803-3, and REQ-6803-4.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from services.backend.integrations.hardened_integrations import (
    build_calendar_create_preview,
    build_gmail_draft_preview,
    fetch_briefing_section,
    prepare_visible_playwright_action,
    search_vault_with_citations,
    sync_vault_note_with_backup,
)
from services.backend.safety.guardian import guardian
from services.backend.schemas.holo_workspace_schemas import Rule8ViolationError


def test_gmail_draft_and_calendar_create_preview_cards():
    guardian.resume()
    gmail_card = build_gmail_draft_preview("alex@example.com", "Status Update", "All checks passed.")
    assert gmail_card.kind == "gmail_draft"
    assert gmail_card.draft_only is True
    assert gmail_card.requires_confirmation is True
    assert gmail_card.payload["folder"] == "Drafts"

    cal_card = build_calendar_create_preview("Design Review", "2026-12-02T10:00:00", "2026-12-02T10:30:00")
    assert cal_card.kind == "calendar_event"
    assert cal_card.create_only is True
    assert cal_card.requires_confirmation is True


def test_vault_sync_creates_bak_backup_and_exact_citations(tmp_path: Path):
    guardian.resume()
    vault_dir = tmp_path / "vault"
    first = sync_vault_note_with_backup("projects/phenom.md", "# Phenom\nLine two notes", vault_dir=vault_dir)
    assert first.written is True
    assert first.backup_path is None

    second = sync_vault_note_with_backup("projects/phenom.md", "# Phenom\nUpdated milestone v47.0", vault_dir=vault_dir)
    assert second.written is True
    assert second.backup_path is not None
    assert Path(second.backup_path).read_text(encoding="utf-8") == "# Phenom\nLine two notes"

    citations = search_vault_with_citations("milestone v47.0", vault_dir=vault_dir)
    assert len(citations) == 1
    assert citations[0].line_number == 2
    assert "Updated milestone v47.0" in citations[0].excerpt


def test_visible_playwright_and_rule8_anti_checkout():
    guardian.resume()
    ok = prepare_visible_playwright_action("https://docs.python.org", "Read asyncio docs")
    assert ok["allowed"] is True
    assert ok["headless"] is False

    with pytest.raises(Rule8ViolationError):
        prepare_visible_playwright_action("https://shop.example.com/checkout", "Click Pay Now")


def test_zero_fabrication_briefing_and_50_cycle_guardian_sla():
    guardian.resume()
    live = fetch_briefing_section("weather", lambda: "Bengaluru: 24C Clear", "OpenMeteo")
    assert live.available is True
    assert "24C" in live.summary

    def _boom() -> str:
        raise RuntimeError("Upstream timeout")

    failed = fetch_briefing_section("finance", _boom, "YahooFinance")
    assert failed.available is False
    assert failed.summary == "Data unavailable"

    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger("phase68_03_sla")
        card = build_gmail_draft_preview("a@b.com", "hi", "body")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        guardian.resume()
        assert card.halted is True
        assert elapsed_ms < 25.0
