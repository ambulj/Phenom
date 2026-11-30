"""
Phenom Encrypted Clipboard History Manager & Sensitive Credential Redactor (Milestone 57.0 - Phase 1).
Listens to Windows clipboard updates, redacts sensitive credentials (Rules 4, 8, 11),
and securely persists history entries to SQLCipher encrypted SQLite.

Invariants:
- Rule 4: 100% offline local processing; zero clipboard data transmitted externally.
- Rule 8 & 11: Secrets isolation. Automatically redacts API keys, JWT tokens, passwords,
  credit cards, and private keys before persistence to disk.
- Thread Safe: Synchronized database access with connection pooling.
"""

import re
import json
import uuid
import threading
from datetime import datetime, timezone
from typing import Optional, List, Tuple, Dict, Any
import pyperclip

from services.backend.schemas.context_interop import (
    ClipboardContentType,
    ClipboardItem,
    ClipboardHistoryQuery,
    ClipboardHistoryResult,
)
from services.backend.memory.db import EncryptedDatabaseManager
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


# Sensitive Credential Redaction Patterns (Rule 8 & 11)
REDACTION_PATTERNS = [
    # API Keys & Tokens
    (r"\b(?:sk|ghp|xoxb|nvapi|AIza)[-_A-Za-z0-9]{16,}\b", "[REDACTED_API_KEY]"),
    # Bearer Tokens
    (r"(?i)\bbearer\s+[-_A-Za-z0-9\.]{16,}\b", "Bearer [REDACTED_TOKEN]"),
    # JWT Tokens (header.payload.signature)
    (r"\bey[-_A-Za-z0-9]{10,}\.ey[-_A-Za-z0-9]{10,}\.[-_A-Za-z0-9]{10,}\b", "[REDACTED_JWT_TOKEN]"),
    # Passwords & Secrets
    (r"(?i)\b(?:password|passwd|secret|apikey|api_key)\s*[:=]\s*['\"]?[^\s'\",;]+['\"]?", "[REDACTED_PASSWORD]"),
    # Credit Card Numbers
    (r"\b(?:\d{4}[ -]?){3}\d{4}\b", "[REDACTED_CREDIT_CARD]"),
    # Private Keys
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----", "[REDACTED_PRIVATE_KEY]"),
]


class ClipboardHistoryManager:
    """Manages encrypted clipboard history and credential redaction."""

    _instance = None
    _lock = threading.Lock()

    def __init__(self, db_manager: Optional[EncryptedDatabaseManager] = None):
        self.db = db_manager or EncryptedDatabaseManager()
        self._last_content_hash: Optional[str] = None
        self._latest_item: Optional[ClipboardItem] = None
        self._init_table()

    @classmethod
    def get_instance(cls) -> "ClipboardHistoryManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def _init_table(self):
        """Initialize encrypted SQLCipher table for clipboard history."""
        conn = self.db.get_connection()
        try:
            with conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS clipboard_history (
                        item_id TEXT PRIMARY KEY,
                        content TEXT NOT NULL,
                        original_length INTEGER NOT NULL,
                        content_type TEXT NOT NULL,
                        timestamp_iso TEXT NOT NULL,
                        is_redacted INTEGER NOT NULL,
                        source_app TEXT
                    );
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_clip_timestamp ON clipboard_history(timestamp_iso);
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_clip_type ON clipboard_history(content_type);
                """)
        finally:
            conn.close()

    @classmethod
    def redact_credentials(cls, text: str) -> Tuple[str, bool]:
        """
        Scan text for sensitive credentials (API keys, passwords, credit cards, JWTs)
        and replace matches with redacted placeholders under Rules 8 & 11.
        """
        if not text:
            return text, False

        redacted = text
        was_redacted = False

        for pattern, replacement in REDACTION_PATTERNS:
            new_text, count = re.subn(pattern, replacement, redacted)
            if count > 0:
                redacted = new_text
                was_redacted = True

        return redacted, was_redacted

    @classmethod
    def detect_content_type(cls, text: str) -> ClipboardContentType:
        """Infer semantic data type of copied clipboard text."""
        trimmed = text.strip()
        if not trimmed:
            return ClipboardContentType.UNKNOWN

        # URL check
        if re.match(r"^https?://[^\s]+$", trimmed):
            return ClipboardContentType.URL

        # JSON check
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                json.loads(trimmed)
                return ClipboardContentType.JSON
            except Exception:
                pass

        # CSV check (multiple lines with consistent comma count)
        lines = [line.strip() for line in trimmed.splitlines() if line.strip()]
        if len(lines) >= 2 and all("," in line for line in lines):
            col_counts = [len(line.split(",")) for line in lines]
            if len(set(col_counts)) == 1 and col_counts[0] >= 2:
                return ClipboardContentType.CSV

        # Markdown check
        if any(line.startswith("# ") or line.startswith("## ") or "|---" in line for line in lines):
            return ClipboardContentType.MARKDOWN

        # Code check
        code_keywords = ["def ", "class ", "import ", "function ", "const ", "let ", "return ", "async ", "await "]
        if any(kw in trimmed for kw in code_keywords) and ("\n" in trimmed or ";" in trimmed):
            return ClipboardContentType.CODE

        return ClipboardContentType.TEXT

    def record_clipboard_content(
        self,
        raw_text: str,
        source_app: Optional[str] = None,
    ) -> Optional[ClipboardItem]:
        """
        Record newly copied text to encrypted database after stripping credentials.
        De-duplicates consecutive identical items.
        """
        if not raw_text or not raw_text.strip():
            return None

        # Redact credentials under Rules 8 & 11
        clean_content, is_redacted = self.redact_credentials(raw_text)

        # De-duplicate consecutive identical copies
        content_hash = hash(clean_content)
        if self._last_content_hash == content_hash:
            return None
        self._last_content_hash = content_hash

        item_id = str(uuid.uuid4())
        now_iso = datetime.now(timezone.utc).isoformat()
        content_type = self.detect_content_type(clean_content)

        item = ClipboardItem(
            item_id=item_id,
            content=clean_content,
            original_length=len(raw_text),
            content_type=content_type,
            timestamp_iso=now_iso,
            is_redacted=is_redacted,
            source_app=source_app or "Windows",
        )

        conn = self.db.get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO clipboard_history 
                    (item_id, content, original_length, content_type, timestamp_iso, is_redacted, source_app)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.item_id,
                        item.content,
                        item.original_length,
                        item.content_type.value,
                        item.timestamp_iso,
                        1 if item.is_redacted else 0,
                        item.source_app,
                    ),
                )
        finally:
            conn.close()

        self._latest_item = item
        return item

    def get_latest_item(self) -> Optional[ClipboardItem]:
        """Return in-memory cached latest clipboard item in sub-millisecond latency."""
        return self._latest_item

    def get_history(
        self,
        limit: int = 20,
        content_type: Optional[ClipboardContentType] = None,
        search_query: Optional[str] = None,
    ) -> List[ClipboardItem]:
        """Query encrypted clipboard history records."""
        conn = self.db.get_connection()
        try:
            sql = "SELECT item_id, content, original_length, content_type, timestamp_iso, is_redacted, source_app FROM clipboard_history"
            conditions = []
            params = []

            if content_type:
                conditions.append("content_type = ?")
                params.append(content_type.value)

            if search_query:
                conditions.append("content LIKE ?")
                params.append(f"%{search_query.strip()}%")

            if conditions:
                sql += " WHERE " + " AND ".join(conditions)

            sql += " ORDER BY timestamp_iso DESC LIMIT ?"
            params.append(min(limit, 100))

            cursor = conn.execute(sql, tuple(params))
            rows = cursor.fetchall()

            items: List[ClipboardItem] = []
            for r in rows:
                items.append(
                    ClipboardItem(
                        item_id=r[0],
                        content=r[1],
                        original_length=r[2],
                        content_type=ClipboardContentType(r[3]),
                        timestamp_iso=r[4],
                        is_redacted=bool(r[5]),
                        source_app=r[6],
                    )
                )
            return items
        finally:
            conn.close()

    def set_system_clipboard(self, text: str) -> None:
        """Safely set the Windows OS system clipboard."""
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        pyperclip.copy(text)
        self.record_clipboard_content(raw_text=text, source_app="Phenom")

        action_log.log_action(
            tool="set_system_clipboard",
            tier=1,
            args={"char_count": len(text)},
            decision="approved",
            result_status="success",
            source="context_interop",
        )

    def get_active_clipboard(self) -> str:
        """Read the live OS system clipboard."""
        try:
            return pyperclip.paste() or ""
        except Exception:
            return ""

    def clear_history(self) -> int:
        """Securely wipe all records from clipboard_history table."""
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        conn = self.db.get_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM clipboard_history;")
                deleted = cursor.rowcount
            self._last_content_hash = None
            self._latest_item = None

            action_log.log_action(
                tool="clear_clipboard_history",
                tier=1,
                args={"deleted_count": deleted},
                decision="approved",
                result_status="success",
                source="context_interop",
            )
            return deleted
        finally:
            conn.close()
