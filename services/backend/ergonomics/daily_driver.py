"""
Phase 67-02: Daily-Driver Ergonomics Engine
- 7-day SQLCipher/SQLite clipboard + OCR retention purge
- Idle-only Documents + vault/ RAG indexer
- Direct coding edits with automatic revert on test failure
- Unified 23:00-07:00 + Gaming Mode quiet hours policy
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import psutil
from pydantic import BaseModel, Field

from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian
from services.backend.schemas.holo_workspace_schemas import enforce_anti_checkout
from services.backend.ui.biome_engine import BiomeEngine

logger = logging.getLogger("phenom.ergonomics.daily_driver")

DEFAULT_RETENTION_DAYS = 7
IDLE_CPU_THRESHOLD_PCT = 35.0
SUPPORTED_RAG_EXTENSIONS = {".md", ".txt", ".rst"}


class RetentionPurgeResult(BaseModel):
    days: int = DEFAULT_RETENTION_DAYS
    clipboard_deleted: int = 0
    ocr_deleted: int = 0
    halted: bool = False


class QuietHoursStatus(BaseModel):
    quiet: bool
    reason: str
    hour: int
    biome: str


class IdleRAGResult(BaseModel):
    indexed_files: int = 0
    skipped_reason: Optional[str] = None
    halted: bool = False


class SafeEditResult(BaseModel):
    applied: bool
    reverted: bool
    test_returncode: int
    file_path: str
    reason: str = ""
    halted: bool = False


def enforce_7_day_retention(
    clipboard_storage: Any,
    visual_store: Any,
    days: int = DEFAULT_RETENTION_DAYS,
) -> RetentionPurgeResult:
    """Purges clipboard and visual OCR records older than `days` (default 7)."""
    if guardian.is_halted:
        return RetentionPurgeResult(days=days, halted=True)

    clip_deleted = int(clipboard_storage.prune_older_than(days=days))
    ocr_deleted = int(visual_store.prune_older_than(days=days))

    action_log.log_action(
        tool="ergonomics.retention_purge",
        tier=1,
        args={"days": days, "clip_deleted": clip_deleted, "ocr_deleted": ocr_deleted},
        decision="auto",
        result_status="success",
    )
    return RetentionPurgeResult(
        days=days,
        clipboard_deleted=clip_deleted,
        ocr_deleted=ocr_deleted,
        halted=False,
    )


class QuietHoursPolicy:
    """Enforces 23:00-07:00 local quiet hours and Gaming Mode suppression."""

    def __init__(self, biome_engine: Optional[BiomeEngine] = None) -> None:
        self._biome_engine = biome_engine or BiomeEngine()

    def evaluate(
        self,
        now: Optional[datetime] = None,
        active_process: Optional[str] = None,
    ) -> QuietHoursStatus:
        dt = now or datetime.now()
        biome_info = self._biome_engine.resolve_biome(active_process or "")
        biome = biome_info.biome_id

        if biome == "gaming_stealth":
            return QuietHoursStatus(quiet=True, reason="gaming_mode", hour=dt.hour, biome=biome)
        if dt.hour >= 23 or dt.hour < 7:
            return QuietHoursStatus(quiet=True, reason="night_hours", hour=dt.hour, biome=biome)
        return QuietHoursStatus(quiet=False, reason="none", hour=dt.hour, biome=biome)


class IdleRAGIndexer:
    """Indexes Documents/ and vault/ text files into SQLite only when system is idle."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        base_dir = Path(__file__).resolve().parent.parent / "data"
        base_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path) if db_path else (base_dir / "idle_rag_index.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_documents (
                    file_path TEXT PRIMARY KEY,
                    content_hash TEXT NOT NULL,
                    snippet TEXT NOT NULL,
                    indexed_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    def index_if_idle(
        self,
        folders: Sequence[str | Path],
        cpu_pct: Optional[float] = None,
        active_process: Optional[str] = None,
    ) -> IdleRAGResult:
        if guardian.is_halted:
            return IdleRAGResult(skipped_reason="guardian_halted", halted=True)

        quiet_status = QuietHoursPolicy().evaluate(active_process=active_process)
        if quiet_status.reason == "gaming_mode":
            return IdleRAGResult(skipped_reason="gaming_mode")

        measured_cpu = (
            float(cpu_pct)
            if cpu_pct is not None
            else float(psutil.cpu_percent(interval=None))
        )
        if measured_cpu >= IDLE_CPU_THRESHOLD_PCT:
            return IdleRAGResult(skipped_reason=f"cpu_busy:{measured_cpu:.1f}%")

        indexed = 0
        now_ts = time.time()
        with self._connect() as conn:
            for folder in folders:
                root = Path(folder)
                if not root.exists() or not root.is_dir():
                    continue
                for path in root.rglob("*"):
                    if guardian.is_halted:
                        return IdleRAGResult(
                            indexed_files=indexed,
                            skipped_reason="guardian_halted",
                            halted=True,
                        )
                    if not path.is_file() or path.suffix.lower() not in SUPPORTED_RAG_EXTENSIONS:
                        continue
                    try:
                        text = path.read_text(encoding="utf-8", errors="ignore")
                    except OSError:
                        continue
                    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                    snippet = text[:500]
                    conn.execute(
                        """
                        INSERT INTO rag_documents (file_path, content_hash, snippet, indexed_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(file_path) DO UPDATE SET
                            content_hash = excluded.content_hash,
                            snippet = excluded.snippet,
                            indexed_at = excluded.indexed_at
                        """,
                        (str(path), digest, snippet, now_ts),
                    )
                    indexed += 1
            conn.commit()

        action_log.log_action(
            tool="ergonomics.idle_rag_index",
            tier=1,
            args={"folders": [str(f) for f in folders], "cpu_pct": measured_cpu, "indexed": indexed},
            decision="auto",
            result_status="success",
        )
        return IdleRAGResult(indexed_files=indexed)

    def count_documents(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM rag_documents").fetchone()
            return int(row["cnt"]) if row else 0


class SafeCodeEditor:
    """Applies direct coding edits and auto-reverts if verification tests fail."""

    @staticmethod
    def apply_edit_with_auto_revert(
        file_path: str | Path,
        new_content: str,
        test_cmd: List[str],
        cwd: Optional[str | Path] = None,
        timeout_sec: float = 60.0,
    ) -> SafeEditResult:
        target = Path(file_path)
        if guardian.is_halted:
            return SafeEditResult(
                applied=False,
                reverted=False,
                test_returncode=-1,
                file_path=str(target),
                reason="guardian_halted",
                halted=True,
            )

        enforce_anti_checkout(new_content[:512])
        if not target.exists():
            raise FileNotFoundError(f"Target file does not exist: {target}")

        original_content = target.read_text(encoding="utf-8")
        target.write_text(new_content, encoding="utf-8")

        proc = subprocess.run(
            test_cmd,
            cwd=str(cwd or target.parent),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            shell=False,
        )

        if proc.returncode == 0:
            action_log.log_action(
                tool="ergonomics.safe_code_edit",
                tier=1,
                args={"file_path": str(target), "test_cmd": test_cmd},
                decision="auto",
                result_status="success",
            )
            return SafeEditResult(
                applied=True,
                reverted=False,
                test_returncode=0,
                file_path=str(target),
                reason="tests_passed",
            )

        # Auto-revert on test failure
        target.write_text(original_content, encoding="utf-8")
        action_log.log_action(
            tool="ergonomics.safe_code_edit",
            tier=1,
            args={"file_path": str(target), "test_cmd": test_cmd, "reverted": True},
            decision="auto",
            result_status="reverted",
        )
        return SafeEditResult(
            applied=False,
            reverted=True,
            test_returncode=proc.returncode,
            file_path=str(target),
            reason="tests_failed_auto_reverted",
        )
