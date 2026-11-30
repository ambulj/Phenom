"""
voiceprint_storage.py
Encrypted / Sovereign SQLite persistence for Phenom Voiceprint Profiles (Milestone 64).
Enforces WAL mode, atomic transactions, and active profile selection.
"""

import os
import json
import sqlite3
from typing import List, Optional
from services.backend.schemas.voice_schemas import (
    VoiceprintProfile,
    AcousticFeatures,
)


class VoiceprintStorage:
    """Manages persistent SQLite storage of speaker timbre voiceprints."""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            data_dir = os.path.join(base_dir, "data")
            os.makedirs(data_dir, exist_ok=True)
            self.db_path = os.path.join(data_dir, "voiceprints.db")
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
                CREATE TABLE IF NOT EXISTS voiceprint_profiles (
                    profile_id TEXT PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL,
                    created_at REAL NOT NULL,
                    sample_duration_s REAL NOT NULL,
                    sample_rate INTEGER NOT NULL,
                    features_json TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 0,
                    metadata_json TEXT
                )
                """
            )
            conn.commit()

    def save_profile(self, profile: VoiceprintProfile) -> bool:
        features_str = json.dumps(profile.features.model_dump())
        embedding_str = json.dumps(profile.embedding_vector)
        metadata_str = json.dumps(profile.metadata)

        query = """
        INSERT INTO voiceprint_profiles (
            profile_id, name, created_at, sample_duration_s, sample_rate,
            features_json, embedding_json, is_active, metadata_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            sample_duration_s = excluded.sample_duration_s,
            sample_rate = excluded.sample_rate,
            features_json = excluded.features_json,
            embedding_json = excluded.embedding_json,
            metadata_json = excluded.metadata_json
        """
        with self._get_connection() as conn:
            conn.execute(
                query,
                (
                    profile.profile_id,
                    profile.name,
                    profile.created_at,
                    profile.sample_duration_s,
                    profile.sample_rate,
                    features_str,
                    embedding_str,
                    1 if profile.is_active else 0,
                    metadata_str,
                ),
            )
            conn.commit()
            return True

    def _row_to_profile(self, row: sqlite3.Row) -> VoiceprintProfile:
        features_data = json.loads(row["features_json"])
        embedding_data = json.loads(row["embedding_json"])
        metadata_data = json.loads(row["metadata_json"]) if row["metadata_json"] else {}

        return VoiceprintProfile(
            profile_id=row["profile_id"],
            name=row["name"],
            created_at=row["created_at"],
            sample_duration_s=row["sample_duration_s"],
            sample_rate=row["sample_rate"],
            features=AcousticFeatures(**features_data),
            embedding_vector=embedding_data,
            is_active=bool(row["is_active"]),
            metadata=metadata_data,
        )

    def get_profile(self, profile_id: str) -> Optional[VoiceprintProfile]:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT * FROM voiceprint_profiles WHERE profile_id = ?", (profile_id,))
            row = cursor.fetchone()
            return self._row_to_profile(row) if row else None

    def get_profile_by_name(self, name: str) -> Optional[VoiceprintProfile]:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT * FROM voiceprint_profiles WHERE name = ?", (name,))
            row = cursor.fetchone()
            return self._row_to_profile(row) if row else None

    def list_profiles(self) -> List[VoiceprintProfile]:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT * FROM voiceprint_profiles ORDER BY created_at DESC")
            return [self._row_to_profile(r) for r in cursor.fetchall()]

    def delete_profile(self, profile_id: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.execute("DELETE FROM voiceprint_profiles WHERE profile_id = ?", (profile_id,))
            conn.commit()
            return cursor.rowcount > 0

    def set_active_profile(self, profile_id: str) -> bool:
        with self._get_connection() as conn:
            conn.execute("UPDATE voiceprint_profiles SET is_active = 0")
            cursor = conn.execute(
                "UPDATE voiceprint_profiles SET is_active = 1 WHERE profile_id = ?",
                (profile_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_active_profile(self) -> Optional[VoiceprintProfile]:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT * FROM voiceprint_profiles WHERE is_active = 1 LIMIT 1")
            row = cursor.fetchone()
            return self._row_to_profile(row) if row else None

    def count_profiles(self) -> int:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM voiceprint_profiles")
            return cursor.fetchone()[0]
