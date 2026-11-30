"""
Phenom Goal Checkpoint Manager
Persists sub-goal progress to SQLite to support atomic state recovery, resume-on-restart,
and zero data loss upon crash or cancellation.
"""

import os
import json
import time
import sqlite3
from typing import Dict, Any, List, Optional


class GoalCheckpointManager:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.path.abspath("services/backend/data/phenom.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            conn.execute("""
            CREATE TABLE IF NOT EXISTS goal_checkpoints (
                goal_id TEXT NOT NULL,
                sub_goal_name TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                completed_at REAL NOT NULL,
                PRIMARY KEY (goal_id, sub_goal_name)
            );
            """)
            conn.commit()

    def save_checkpoint(
        self,
        goal_id: str,
        sub_goal_name: str,
        status: str,
        result: Optional[Any] = None
    ) -> None:
        """Atomically saves or updates a sub-goal checkpoint."""
        serialized_result = None
        if result is not None:
            try:
                serialized_result = json.dumps(result, default=str)
            except Exception:
                serialized_result = str(result)

        now = time.time()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
            INSERT OR REPLACE INTO goal_checkpoints (goal_id, sub_goal_name, status, result_json, completed_at)
            VALUES (?, ?, ?, ?, ?);
            """, (goal_id, sub_goal_name, status, serialized_result, now))
            conn.commit()

    def get_checkpoints(self, goal_id: str) -> List[Dict[str, Any]]:
        """Retrieves all checkpoints for a goal in chronological order."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
            SELECT goal_id, sub_goal_name, status, result_json, completed_at
            FROM goal_checkpoints
            WHERE goal_id = ?
            ORDER BY completed_at ASC;
            """, (goal_id,))
            rows = cursor.fetchall()

        results = []
        for r in rows:
            parsed_result = None
            if r["result_json"]:
                try:
                    parsed_result = json.loads(r["result_json"])
                except Exception:
                    parsed_result = r["result_json"]
            results.append({
                "goal_id": r["goal_id"],
                "sub_goal_name": r["sub_goal_name"],
                "status": r["status"],
                "result": parsed_result,
                "completed_at": r["completed_at"]
            })
        return results

    def get_completed_subgoals(self, goal_id: str) -> Dict[str, Any]:
        """Returns a mapping of {sub_goal_name: result} for all completed sub-goals."""
        checkpoints = self.get_checkpoints(goal_id)
        return {
            cp["sub_goal_name"]: cp["result"]
            for cp in checkpoints
            if cp["status"] == "completed"
        }

    def clear_checkpoints(self, goal_id: str) -> None:
        """Removes all checkpoints for a completed or aborted goal."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM goal_checkpoints WHERE goal_id = ?;", (goal_id,))
            conn.commit()

    def list_all_checkpoint_goals(self) -> List[str]:
        """Returns distinct goal_ids that have stored checkpoints."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT goal_id FROM goal_checkpoints;")
            return [row[0] for row in cursor.fetchall()]


goal_checkpoint_manager = GoalCheckpointManager()
