"""
Phase 68-03: Hardened Daily-Driver Integrations
- Gmail IMAP Drafts-only & Google Calendar create-only with preview cards (Rule 9)
- Bidirectional c:\Phenom\vault\ sync with atomic .bak backups & exact file/line citations
- Visible Chromium Playwright launcher config with Rule 8 stop-before-checkout
- Zero-fabrication Finance/News/Weather briefings ("Data unavailable" on failure)
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian
from services.backend.schemas.holo_workspace_schemas import enforce_anti_checkout

logger = logging.getLogger("phenom.integrations.hardened")

DEFAULT_VAULT_DIR = Path(__file__).resolve().parents[3] / "vault"


class PreviewCard(BaseModel):
    kind: str  # "gmail_draft" | "calendar_event"
    title: str
    summary: str
    requires_confirmation: bool = True
    draft_only: bool = True
    create_only: bool = True
    payload: Dict[str, Any] = Field(default_factory=dict)
    halted: bool = False


class VaultCitation(BaseModel):
    file_path: str
    line_number: int
    excerpt: str


class VaultSyncResult(BaseModel):
    written: bool
    backup_path: Optional[str] = None
    file_path: str
    halted: bool = False


class BriefingItem(BaseModel):
    category: str  # "finance" | "news" | "weather"
    available: bool
    summary: str
    source: Optional[str] = None


def build_gmail_draft_preview(
    to_addr: str,
    subject: str,
    body: str,
    confirmed: bool = False,
) -> PreviewCard:
    """
    Rule 9: Gmail is drafts-only, never send. Returns a preview card before saving.
    """
    if guardian.is_halted:
        return PreviewCard(
            kind="gmail_draft",
            title="Halted",
            summary="Guardian kill switch active.",
            halted=True,
        )
    enforce_anti_checkout(f"{subject} {body[:256]}")
    card = PreviewCard(
        kind="gmail_draft",
        title=f"Gmail Draft -> {to_addr}",
        summary=f"Subject: {subject} ({len(body)} chars) [Drafts-only, never sent]",
        requires_confirmation=not confirmed,
        draft_only=True,
        payload={"to": to_addr, "subject": subject, "folder": "Drafts", "confirmed": confirmed},
    )
    action_log.log_action(
        tool="integrations.gmail_draft_preview",
        tier=2 if confirmed else 1,
        args={"to": to_addr, "subject": subject, "confirmed": confirmed},
        decision="approved" if confirmed else "auto",
        result_status="success",
    )
    return card


def build_calendar_create_preview(
    title: str,
    start_iso: str,
    end_iso: str,
    confirmed: bool = False,
) -> PreviewCard:
    """
    Rule 9: Calendar is create-only, never delete/edit others' events.
    """
    if guardian.is_halted:
        return PreviewCard(
            kind="calendar_event",
            title="Halted",
            summary="Guardian kill switch active.",
            halted=True,
        )
    enforce_anti_checkout(title)
    card = PreviewCard(
        kind="calendar_event",
        title=f"Calendar Event -> {title}",
        summary=f"{start_iso} to {end_iso} [Create-only]",
        requires_confirmation=not confirmed,
        create_only=True,
        payload={"title": title, "start_iso": start_iso, "end_iso": end_iso, "confirmed": confirmed},
    )
    action_log.log_action(
        tool="integrations.calendar_create_preview",
        tier=2 if confirmed else 1,
        args={"title": title, "start_iso": start_iso, "confirmed": confirmed},
        decision="approved" if confirmed else "auto",
        result_status="success",
    )
    return card


def sync_vault_note_with_backup(
    note_rel_path: str,
    new_content: str,
    vault_dir: Optional[Path] = None,
) -> VaultSyncResult:
    """
    Writes a note inside `vault/` after creating an atomic `.bak` backup of any existing file.
    """
    root = (vault_dir or DEFAULT_VAULT_DIR).resolve()
    target = (root / note_rel_path).resolve()
    if not str(target).startswith(str(root)):
        raise ValueError("Path traversal outside vault/ is prohibited")

    if guardian.is_halted:
        return VaultSyncResult(written=False, file_path=str(target), halted=True)

    enforce_anti_checkout(new_content[:256])
    target.parent.mkdir(parents=True, exist_ok=True)
    backup_path: Optional[str] = None
    if target.exists():
        bak = target.with_suffix(target.suffix + ".bak")
        shutil.copy2(target, bak)
        backup_path = str(bak)

    tmp_path = target.with_suffix(target.suffix + ".tmp")
    tmp_path.write_text(new_content, encoding="utf-8")
    tmp_path.replace(target)

    action_log.log_action(
        tool="integrations.vault_sync",
        tier=1,
        args={"file_path": str(target), "has_backup": bool(backup_path)},
        decision="auto",
        result_status="success",
    )
    return VaultSyncResult(written=True, backup_path=backup_path, file_path=str(target))


def search_vault_with_citations(
    query: str,
    vault_dir: Optional[Path] = None,
    limit: int = 5,
) -> List[VaultCitation]:
    """Searches `vault/` markdown files and returns exact file/line citations."""
    if guardian.is_halted:
        return []
    root = (vault_dir or DEFAULT_VAULT_DIR).resolve()
    if not root.exists():
        return []
    q = query.strip().lower()
    if not q:
        return []

    citations: List[VaultCitation] = []
    for md in sorted(root.rglob("*.md")):
        try:
            lines = md.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for idx, line in enumerate(lines, start=1):
            if q in line.lower():
                citations.append(
                    VaultCitation(
                        file_path=str(md),
                        line_number=idx,
                        excerpt=line.strip()[:200],
                    )
                )
                if len(citations) >= limit:
                    return citations
    return citations


def prepare_visible_playwright_action(url: str, action_label: str) -> Dict[str, Any]:
    """
    Prepares a visible Chromium Playwright action (headless=False) and enforces Rule 8
    (stop before any checkout, payment, or purchase step).
    """
    if guardian.is_halted:
        return {"allowed": False, "headless": False, "halted": True, "reason": "guardian_halted"}
    enforce_anti_checkout(f"{url} {action_label}")
    return {
        "allowed": True,
        "headless": False,
        "url": url,
        "action_label": action_label,
        "halted": False,
    }


def fetch_briefing_section(
    category: str,
    fetcher: Callable[[], str],
    source_name: str,
) -> BriefingItem:
    """
    Executes a live briefing fetcher without ever fabricating fallback values.
    Returns explicit 'Data unavailable' on any failure.
    """
    if guardian.is_halted:
        return BriefingItem(category=category, available=False, summary="Data unavailable (halted)")
    try:
        data = (fetcher() or "").strip()
        if not data:
            return BriefingItem(category=category, available=False, summary="Data unavailable")
        return BriefingItem(category=category, available=True, summary=data, source=source_name)
    except Exception as exc:
        logger.warning("Briefing fetch failed for %s: %s", category, exc)
        return BriefingItem(category=category, available=False, summary="Data unavailable")
