"""
Phenom Goal Memory Manager (SQLCipher Encrypted Storage)
Persists full goal execution histories (goal charter, status, timing, and each step/tool execution)
to an encrypted SQLite database using SQLCipher.
Enforces atomic step writes and provides query access for context recall and REST telemetry.
"""

from __future__ import annotations

import os
import json
import logging
from typing import Optional, List, Dict, Any

try:
    import sqlcipher3 as sqlite_driver
    IS_SQLCIPHER = True
except ImportError:
    import sqlite3 as sqlite_driver
    IS_SQLCIPHER = False

from services.backend.memory.db import get_or_create_master_key, DEFAULT_DB_PATH
from services.backend.schemas.goal_schemas import GoalMemoryEntry, GoalStepEntry

logger = logging.getLogger(__name__)


class GoalMemoryManager:
    """Manages encrypted persistence of goals and fine-grained steps."""

    def __init__(self, db_path: Optional[str] = None, encryption_key: Optional[str] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self.key = encryption_key or get_or_create_master_key()
        self._init_schema()

    def get_connection(self):
        """Returns an open database connection with PRAGMA key configured for SQLCipher."""
        conn = sqlite_driver.connect(self.db_path, timeout=30.0)
        if IS_SQLCIPHER and self.key:
            conn.execute(f"PRAGMA key = '{self.key}';")
            conn.execute("PRAGMA cipher_compatibility = 4;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 30000;")
        return conn

    def _init_schema(self) -> None:
        """Initializes goals and goal_steps tables with foreign keys and indices."""
        with self.get_connection() as conn:
            conn.execute("""
            CREATE TABLE IF NOT EXISTS goals (
                id TEXT PRIMARY KEY,
                goal_text TEXT NOT NULL,
                status TEXT NOT NULL,
                model_used TEXT,
                started_at REAL NOT NULL,
                completed_at REAL,
                duration_ms REAL
            );
            """)
            conn.execute("""
            CREATE TABLE IF NOT EXISTS goal_steps (
                id TEXT PRIMARY KEY,
                goal_id TEXT NOT NULL,
                sub_goal_name TEXT,
                step_type TEXT NOT NULL,
                tool_name TEXT,
                tool_args_json TEXT,
                result_json TEXT,
                timestamp REAL NOT NULL,
                FOREIGN KEY(goal_id) REFERENCES goals(id)
            );
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_goal_steps_goal_id ON goal_steps(goal_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_goals_started_at ON goals(started_at);")
            conn.commit()

    def save_goal(self, entry: GoalMemoryEntry) -> None:
        """Atomically inserts or updates a goal master record."""
        with self.get_connection() as conn:
            conn.execute("""
            INSERT INTO goals (id, goal_text, status, model_used, started_at, completed_at, duration_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                model_used = excluded.model_used,
                completed_at = excluded.completed_at,
                duration_ms = excluded.duration_ms;
            """, (
                entry.id,
                entry.goal_text,
                entry.status.value,
                entry.model_used,
                entry.started_at,
                entry.completed_at,
                entry.duration_ms
            ))
            conn.commit()

    def update_goal_status(
        self,
        goal_id: str,
        status: str,
        completed_at: Optional[float] = None,
        duration_ms: Optional[float] = None
    ) -> None:
        """Updates goal terminal status and completion metrics."""
        with self.get_connection() as conn:
            conn.execute("""
            UPDATE goals
            SET status = ?, completed_at = ?, duration_ms = ?
            WHERE id = ?;
            """, (status, completed_at, duration_ms, goal_id))
            conn.commit()

    def append_step(self, step_entry: GoalStepEntry) -> None:
        """Atomically inserts a single execution step to prevent partial records."""
        with self.get_connection() as conn:
            conn.execute("""
            INSERT INTO goal_steps (
                id, goal_id, sub_goal_name, step_type, tool_name, tool_args_json, result_json, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                step_entry.id,
                step_entry.goal_id,
                step_entry.sub_goal_name,
                step_entry.step_type.value,
                step_entry.tool_name,
                step_entry.tool_args_json,
                step_entry.result_json,
                step_entry.timestamp
            ))
            conn.commit()

    def get_goal(self, goal_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single goal record by ID."""
        with self.get_connection() as conn:
            cursor = conn.execute("""
            SELECT id, goal_text, status, model_used, started_at, completed_at, duration_ms
            FROM goals WHERE id = ?;
            """, (goal_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "id": row[0],
                "goal_text": row[1],
                "status": row[2],
                "model_used": row[3],
                "started_at": row[4],
                "completed_at": row[5],
                "duration_ms": row[6]
            }

    def get_goal_steps(self, goal_id: str) -> List[Dict[str, Any]]:
        """Retrieves all steps for a goal in chronological sequence."""
        with self.get_connection() as conn:
            cursor = conn.execute("""
            SELECT id, goal_id, sub_goal_name, step_type, tool_name, tool_args_json, result_json, timestamp
            FROM goal_steps
            WHERE goal_id = ?
            ORDER BY timestamp ASC, rowid ASC;
            """, (goal_id,))
            rows = cursor.fetchall()
            steps = []
            for r in rows:
                tool_args = None
                if r[5]:
                    try:
                        tool_args = json.loads(r[5])
                    except Exception:
                        tool_args = r[5]
                result_data = None
                if r[6]:
                    try:
                        result_data = json.loads(r[6])
                    except Exception:
                        result_data = r[6]

                steps.append({
                    "id": r[0],
                    "goal_id": r[1],
                    "sub_goal_name": r[2],
                    "step_type": r[3],
                    "tool_name": r[4],
                    "tool_args": tool_args,
                    "result": result_data,
                    "timestamp": r[7]
                })
            return steps

    def list_goals(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Lists recent goals ordered newest first."""
        with self.get_connection() as conn:
            cursor = conn.execute("""
            SELECT id, goal_text, status, model_used, started_at, completed_at, duration_ms
            FROM goals
            ORDER BY started_at DESC
            LIMIT ?;
            """, (limit,))
            rows = cursor.fetchall()
            return [
                {
                    "id": r[0],
                    "goal_text": r[1],
                    "status": r[2],
                    "model_used": r[3],
                    "started_at": r[4],
                    "completed_at": r[5],
                    "duration_ms": r[6]
                }
                for r in rows
            ]

    def search_goals_by_keywords(self, keywords: List[str], limit: int = 5) -> List[Dict[str, Any]]:
        """Searches past goals by matching keyword tokens in goal_text."""
        if not keywords:
            return []

        all_goals = self.list_goals(limit=200)
        scored_goals = []
        clean_kws = [k.lower().strip() for k in keywords if len(k.strip()) >= 3]

        for g in all_goals:
            text_lower = g["goal_text"].lower()
            score = sum(1 for kw in clean_kws if kw in text_lower)
            if score > 0:
                scored_goals.append((score, g))

        scored_goals.sort(key=lambda item: (item[0], item[1]["started_at"]), reverse=True)
        return [item[1] for item in scored_goals[:limit]]


# Default singleton instance
goal_memory_manager = GoalMemoryManager()
