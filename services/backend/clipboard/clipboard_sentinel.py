"""
clipboard_sentinel.py
Continuous sovereign Windows clipboard monitor & multi-modal content classifier.
Enforces Guardian kill switch checks (< 25ms SLA) and ActionLog metadata auditing (Rule 2).
"""

import os
import re
import time
import hashlib
import uuid
from typing import Optional, List, Dict, Any, Callable
from collections import deque

try:
    import win32clipboard
    _WIN32_AVAILABLE = True
except ImportError:
    _WIN32_AVAILABLE = False

from services.backend.schemas.clipboard_schemas import (
    ClipboardItem,
    ClipboardFormat,
    RedactionReport,
)
from services.backend.clipboard.privacy_redactor import PrivacyRedactor
from services.backend.clipboard.clipboard_storage import ClipboardStorage
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class ClipboardSentinel:
    """Monitors OS clipboard sequence updates, sanitizes, classifies, and buffers clips in RAM."""

    def __init__(
        self,
        storage: Optional[ClipboardStorage] = None,
        max_ram_buffer: int = 100,
        enable_persistence: bool = True,
    ):
        self.storage = storage or ClipboardStorage()
        self.max_ram_buffer = max_ram_buffer
        self.enable_persistence = enable_persistence
        self.ram_buffer: deque[ClipboardItem] = deque(maxlen=max_ram_buffer)
        self.last_sequence_num: int = 0
        self.last_content_hash: Optional[str] = None
        self._is_running: bool = False
        self._on_item_captured_callbacks: List[Callable[[ClipboardItem], None]] = []

    def register_listener(self, callback: Callable[[ClipboardItem], None]) -> None:
        """Registers a callback to receive newly captured and sanitized clipboard items."""
        self._on_item_captured_callbacks.append(callback)

    def get_clipboard_sequence(self) -> int:
        """Retrieves OS clipboard sequence number or fallback timestamp if win32 unavailable."""
        if _WIN32_AVAILABLE:
            try:
                return win32clipboard.GetClipboardSequenceNumber()
            except Exception:
                return int(time.time() * 1000)
        return int(time.time() * 1000)

    def read_raw_clipboard_text(self) -> Optional[str]:
        """Safely reads plain text from OS clipboard without throwing exceptions."""
        if _WIN32_AVAILABLE:
            try:
                win32clipboard.OpenClipboard()
                try:
                    if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
                        data = win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
                        return str(data) if data is not None else None
                finally:
                    win32clipboard.CloseClipboard()
            except Exception:
                pass

        # Fallback to pyperclip
        try:
            import pyperclip
            return pyperclip.paste()
        except Exception:
            return None

    def classify_content(self, text: str) -> ClipboardFormat:
        """Classifies content format using fast structural heuristics."""
        stripped = text.strip()
        if not stripped:
            return ClipboardFormat.TEXT

        # 1. URL Detection
        url_pattern = re.compile(
            r"^(?:https?|ftp)://[^\s/$.?#].[^\s]*$",
            re.IGNORECASE,
        )
        if url_pattern.match(stripped):
            return ClipboardFormat.URL

        # 2. File Path Detection (Windows drive or UNC, or UNIX absolute)
        file_path_pattern = re.compile(
            r"^(?:[A-Za-z]:\\[^<>:\"|?*\n\r]+|/(?:[^/\0\n\r]+/)+[^/\0\n\r]*)$"
        )
        if file_path_pattern.match(stripped) and len(stripped) < 260:
            return ClipboardFormat.FILE_PATH

        # 3. Tabular / Markdown Table Detection
        lines = [line.strip() for line in stripped.splitlines() if line.strip()]
        if len(lines) >= 2:
            is_md_table = all(line.startswith("|") and line.endswith("|") for line in lines[:3])
            has_separator = any(re.match(r"^\|(?:\s*:?-+:?\s*\|)+$", line) for line in lines[:3])
            if is_md_table or has_separator:
                return ClipboardFormat.TABLE

            # CSV / TSV check
            if all(line.count("\t") >= 2 for line in lines[:3]):
                return ClipboardFormat.TABLE
            if all(line.count(",") >= 2 for line in lines[:3]):
                return ClipboardFormat.TABLE

        # 4. Code Detection Heuristics
        code_indicators = [
            r"\bdef\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\(",
            r"\bclass\s+[a-zA-Z_][a-zA-Z0-9_]*\b",
            r"\bimport\s+[a-zA-Z_][a-zA-Z0-9_]*\b",
            r"\bfrom\s+[a-zA-Z_][a-zA-Z0-9_]*\s+import\b",
            r"\bfunction\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\(",
            r"\bconst\s+[a-zA-Z_][a-zA-Z0-9_]*\s*=",
            r"\blet\s+[a-zA-Z_][a-zA-Z0-9_]*\s*=",
            r"\bvar\s+[a-zA-Z_][a-zA-Z0-9_]*\s*=",
            r"console\.log\(",
            r"public\s+static\s+void\s+main",
            r"#include\s+<",
            r"SELECT\s+.*?\s+FROM\s+",
        ]
        code_score = sum(1 for pattern in code_indicators if re.search(pattern, stripped))
        if code_score >= 1 or (len(lines) >= 3 and any("{" in l or ";" in l for l in lines)):
            return ClipboardFormat.CODE

        return ClipboardFormat.TEXT

    def process_raw_text(
        self,
        text: str,
        source_app: Optional[str] = None,
        source_title: Optional[str] = None,
    ) -> Optional[ClipboardItem]:
        """
        Enforces Guardian check (< 25ms SLA), sanitizes credentials, classifies format,
        buffers in RAM, and persists to encrypted SQLite.
        """
        # Universal Guardian Emergency Stop SLA Check (Rule 3)
        t_guard_start = time.perf_counter()
        if guardian.is_halted:
            action_log.log_action(
                tool="clipboard_sentinel",
                tier=0,
                args={"reason": "Guardian emergency stop engaged during clipboard capture"},
                decision="denied",
                result_status="blocked",
            )
            return None
        t_guard = (time.perf_counter() - t_guard_start) * 1000.0
        if t_guard > 25.0:
            raise AssertionError(f"Guardian SLA check exceeded 25ms ceiling: {t_guard:.2f}ms")

        if not text:
            return None

        # 1. Privacy Redaction
        redaction_report: RedactionReport = PrivacyRedactor.sanitize(text)
        sanitized_text = redaction_report.sanitized_text

        # 2. Content Hash & Deduplication check
        content_hash = hashlib.sha256(sanitized_text.encode("utf-8")).hexdigest()
        if content_hash == self.last_content_hash:
            return None  # Unchanged clip

        self.last_content_hash = content_hash

        # 3. Format Classification
        c_format = self.classify_content(sanitized_text)

        # 4. Build Canonical Item
        lines = sanitized_text.splitlines()
        item = ClipboardItem(
            item_id=str(uuid.uuid4()),
            timestamp=time.time(),
            raw_format=c_format,
            content_text=sanitized_text,
            char_count=len(sanitized_text),
            line_count=len(lines) if lines else 1,
            source_app=source_app,
            source_title=source_title,
            is_redacted=redaction_report.has_redactions,
            redactions=redaction_report.redactions,
            tags=[c_format.value] + (["redacted"] if redaction_report.has_redactions else []),
            content_hash=content_hash,
            metadata={
                "has_redactions": redaction_report.has_redactions,
                "redaction_count": len(redaction_report.redactions),
            },
        )

        # 5. Buffer in RAM
        self.ram_buffer.appendleft(item)

        # 6. Persist to SQLite
        if self.enable_persistence:
            self.storage.save_item(item)

        # 7. ActionLog Auditing (Rule 2: Never log file contents, secrets, or raw text)
        action_log.log_action(
            tool="clipboard_sentinel",
            tier=0,
            args={
                "action": "capture",
                "item_id": item.item_id,
                "format": c_format.value,
                "char_count": item.char_count,
                "line_count": item.line_count,
                "is_redacted": item.is_redacted,
                "redaction_count": len(item.redactions),
                "source_app": source_app,
            },
            decision="approved",
            result_status="success",
        )

        # 8. Dispatch to registered listeners
        for callback in self._on_item_captured_callbacks:
            try:
                callback(item)
            except Exception:
                pass

        return item

    def poll_once(
        self,
        source_app: Optional[str] = None,
        source_title: Optional[str] = None,
    ) -> Optional[ClipboardItem]:
        """Polls for new clipboard sequence changes and processes raw text if updated."""
        seq = self.get_clipboard_sequence()
        if seq != self.last_sequence_num:
            self.last_sequence_num = seq
            raw_text = self.read_raw_clipboard_text()
            if raw_text:
                return self.process_raw_text(
                    raw_text,
                    source_app=source_app,
                    source_title=source_title,
                )
        return None

    def get_recent_clips(self, limit: int = 20) -> List[ClipboardItem]:
        """Returns recent clips from volatile RAM buffer first, falling back to disk if needed."""
        items = list(self.ram_buffer)[:limit]
        if len(items) < limit and self.enable_persistence:
            persisted = self.storage.list_items(limit=limit)
            seen_hashes = {it.content_hash for it in items}
            for p in persisted:
                if p.content_hash not in seen_hashes:
                    items.append(p)
                    seen_hashes.add(p.content_hash)
                if len(items) >= limit:
                    break
        return items

    def clear_ram_buffer(self) -> None:
        """Purges volatile RAM buffer immediately."""
        self.ram_buffer.clear()
        self.last_content_hash = None
