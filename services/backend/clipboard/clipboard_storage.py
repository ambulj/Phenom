"""
clipboard_storage.py
Encrypted / Sovereign SQLite persistence for Phenom Semantic Clipboard history.
Enforces WAL mode, atomic transactions, and deduplication by content hash.
"""

import os
import json
import sqlite3
from typing import List, Optional
from services.backend.schemas.clipboard_schemas import (
    ClipboardItem,
    ClipboardFormat,
    RedactedSpan,
)


class ClipboardStorage:
    """Manages persistent SQLite storage of sanitized clipboard records."""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            data_dir = os.path.join(base_dir, "data")
            os.makedirs(data_dir, exist_ok=True)
            self.db_path = os.path.join(data_dir, "semantic_clipboard.db")
        else:
            self.db_path = db_path
            os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)

        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS semantic_clipboard_items (
                    item_id TEXT PRIMARY KEY,
                    timestamp REAL NOT NULL,
                    raw_format TEXT NOT NULL,
                    content_text TEXT NOT NULL,
                    char_count INTEGER NOT NULL,
                    line_count INTEGER NOT NULL,
                    source_app TEXT,
                    source_title TEXT,
                    language_hint TEXT,
                    is_redacted INTEGER NOT NULL DEFAULT 0,
                    redactions_json TEXT,
                    tags_json TEXT,
                    content_hash TEXT UNIQUE NOT NULL,
                    metadata_json TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_clipboard_timestamp ON semantic_clipboard_items (timestamp DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_clipboard_format ON semantic_clipboard_items (raw_format)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_clipboard_hash ON semantic_clipboard_items (content_hash)"
            )
            conn.commit()

    def save_item(self, item: ClipboardItem) -> bool:
        """
        Inserts a new clipboard item.
        If content_hash already exists, updates the timestamp and source metadata (bump to top).
        """
        redactions_str = json.dumps([r.model_dump() for r in item.redactions])
        tags_str = json.dumps(item.tags)
        metadata_str = json.dumps(item.metadata)

        query = """
        INSERT INTO semantic_clipboard_items (
            item_id, timestamp, raw_format, content_text, char_count, line_count,
            source_app, source_title, language_hint, is_redacted,
            redactions_json, tags_json, content_hash, metadata_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(content_hash) DO UPDATE SET
            timestamp = excluded.timestamp,
            source_app = COALESCE(excluded.source_app, semantic_clipboard_items.source_app),
            source_title = COALESCE(excluded.source_title, semantic_clipboard_items.source_title),
            metadata_json = excluded.metadata_json
        """
        with self._get_connection() as conn:
            conn.execute(
                query,
                (
                    item.item_id,
                    item.timestamp,
                    item.raw_format.value,
                    item.content_text,
                    item.char_count,
                    item.line_count,
                    item.source_app,
                    item.source_title,
                    item.language_hint,
                    1 if item.is_redacted else 0,
                    redactions_str,
                    tags_str,
                    item.content_hash,
                    metadata_str,
                ),
            )
            conn.commit()
            return True

    def _row_to_item(self, row: sqlite3.Row) -> ClipboardItem:
        redactions_data = json.loads(row["redactions_json"]) if row["redactions_json"] else []
        redactions = [RedactedSpan(**r) for r in redactions_data]
        tags = json.loads(row["tags_json"]) if row["tags_json"] else []
        metadata = json.loads(row["metadata_json"]) if row["metadata_json"] else {}

        return ClipboardItem(
            item_id=row["item_id"],
            timestamp=row["timestamp"],
            raw_format=ClipboardFormat(row["raw_format"]),
            content_text=row["content_text"],
            char_count=row["char_count"],
            line_count=row["line_count"],
            source_app=row["source_app"],
            source_title=row["source_title"],
            language_hint=row["language_hint"],
            is_redacted=bool(row["is_redacted"]),
            redactions=redactions,
            tags=tags,
            content_hash=row["content_hash"],
            metadata=metadata,
        )

    def get_item(self, item_id: str) -> Optional[ClipboardItem]:
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM semantic_clipboard_items WHERE item_id = ?",
                (item_id,),
            )
            row = cursor.fetchone()
            if row:
                return self._row_to_item(row)
            return None

    def get_item_by_hash(self, content_hash: str) -> Optional[ClipboardItem]:
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM semantic_clipboard_items WHERE content_hash = ?",
                (content_hash,),
            )
            row = cursor.fetchone()
            if row:
                return self._row_to_item(row)
            return None

    def list_items(
        self,
        limit: int = 50,
        offset: int = 0,
        format_filter: Optional[ClipboardFormat] = None,
    ) -> List[ClipboardItem]:
        with self._get_connection() as conn:
            if format_filter:
                cursor = conn.execute(
                    """
                    SELECT * FROM semantic_clipboard_items 
                    WHERE raw_format = ? 
                    ORDER BY timestamp DESC 
                    LIMIT ? OFFSET ?
                    """,
                    (format_filter.value, limit, offset),
                )
            else:
                cursor = conn.execute(
                    """
                    SELECT * FROM semantic_clipboard_items 
                    ORDER BY timestamp DESC 
                    LIMIT ? OFFSET ?
                    """,
                    (limit, offset),
                )
            return [self._row_to_item(row) for row in cursor.fetchall()]

    def search_items_text(self, query: str, limit: int = 20) -> List[ClipboardItem]:
        like_query = f"%{query}%"
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM semantic_clipboard_items
                WHERE content_text LIKE ? OR source_title LIKE ? OR tags_json LIKE ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (like_query, like_query, like_query, limit),
            )
            return [self._row_to_item(row) for row in cursor.fetchall()]

    def delete_item(self, item_id: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.execute(
                "DELETE FROM semantic_clipboard_items WHERE item_id = ?",
                (item_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def purge_all(self) -> int:
        with self._get_connection() as conn:
            cursor = conn.execute("DELETE FROM semantic_clipboard_items")
            conn.commit()
            return cursor.rowcount

    def prune_older_than(self, days: int = 7) -> int:
        """Purges clipboard items older than `days` days (default 7-day retention)."""
        import time
        cutoff_ts = time.time() - (days * 86400.0)
        with self._get_connection() as conn:
            cursor = conn.execute(
                "DELETE FROM semantic_clipboard_items WHERE timestamp < ?",
                (cutoff_ts,),
            )
            conn.commit()
            return cursor.rowcount

    def count_items(self) -> int:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM semantic_clipboard_items")
            return cursor.fetchone()[0]
