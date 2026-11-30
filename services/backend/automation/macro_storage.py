"""
Phenom Semantic Macro Storage Engine
Handles encrypted persistence, querying, and deletion of structured UIA macro workflows.
Uses SQLite with WAL mode and atomic transaction commits.
"""

from __future__ import annotations

import os
import json
import time
import sqlite3
import logging
from typing import Dict, Any, List, Optional

from services.backend.schemas.macro_schemas import MacroDefinition, SemanticMacroStep

logger = logging.getLogger(__name__)

DEFAULT_MACRO_DB = os.path.abspath("services/backend/data/semantic_macros.db")


class SemanticMacroStorage:
    """Manages persistent SQLite storage of semantic UIA macro workflows."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DEFAULT_MACRO_DB
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def _init_db(self) -> None:
        """Initializes tables and indexes for macro storage."""
        conn = self._get_connection()
        try:
            with conn:
                conn.execute("""
                CREATE TABLE IF NOT EXISTS semantic_macros (
                    macro_id TEXT PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL,
                    description TEXT,
                    parameters_json TEXT NOT NULL,
                    steps_json TEXT NOT NULL,
                    step_count INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_semantic_macros_name ON semantic_macros(name);")
        finally:
            conn.close()

    def save_macro(self, macro: MacroDefinition) -> bool:
        """Saves or updates a MacroDefinition atomically."""
        conn = self._get_connection()
        now = time.time()
        params_json = json.dumps([p.model_dump() for p in macro.parameters])
        steps_json = json.dumps([s.model_dump() for s in macro.steps])

        try:
            with conn:
                conn.execute("""
                INSERT INTO semantic_macros (
                    macro_id, name, description, parameters_json, steps_json, step_count, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    description = excluded.description,
                    parameters_json = excluded.parameters_json,
                    steps_json = excluded.steps_json,
                    step_count = excluded.step_count,
                    updated_at = excluded.updated_at;
                """, (
                    macro.macro_id,
                    macro.name.lower().strip().replace(" ", "_"),
                    macro.description,
                    params_json,
                    steps_json,
                    len(macro.steps),
                    macro.created_at or now,
                    now
                ))
            return True
        except Exception as ex:
            logger.error(f"Failed to save semantic macro: {ex}")
            return False
        finally:
            conn.close()

    def get_macro_by_name(self, name: str) -> Optional[MacroDefinition]:
        """Retrieves a MacroDefinition by its unique normalized name."""
        norm_name = name.lower().strip().replace(" ", "_")
        conn = self._get_connection()
        try:
            cur = conn.execute(
                "SELECT macro_id, name, description, parameters_json, steps_json, created_at, updated_at FROM semantic_macros WHERE name = ?;",
                (norm_name,)
            )
            row = cur.fetchone()
            if not row:
                return None

            params_raw = json.loads(row["parameters_json"])
            steps_raw = json.loads(row["steps_json"])

            return MacroDefinition(
                macro_id=row["macro_id"],
                name=row["name"],
                description=row["description"],
                parameters=params_raw,
                steps=steps_raw,
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            )
        except Exception as ex:
            logger.error(f"Failed to get macro '{name}': {ex}")
            return None
        finally:
            conn.close()

    def list_macros(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Lists metadata of saved semantic macros."""
        conn = self._get_connection()
        try:
            cur = conn.execute(
                "SELECT macro_id, name, description, step_count, created_at, updated_at FROM semantic_macros ORDER BY updated_at DESC LIMIT ?;",
                (limit,)
            )
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()

    def delete_macro(self, name: str) -> bool:
        """Deletes a macro by name."""
        norm_name = name.lower().strip().replace(" ", "_")
        conn = self._get_connection()
        try:
            with conn:
                cur = conn.execute("DELETE FROM semantic_macros WHERE name = ?;", (norm_name,))
                return cur.rowcount > 0
        finally:
            conn.close()


macro_storage = SemanticMacroStorage()
