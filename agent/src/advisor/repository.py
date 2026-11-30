from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class VersionConflictError(Exception):
    pass


class AdvisorRepository:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._migrate()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _migrate(self) -> None:
        with self._connect() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS advisor_profiles(
              profile_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, current_version INTEGER NOT NULL,
              content_hash TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted_at TEXT);
            CREATE TABLE IF NOT EXISTS advisor_profile_versions(
              profile_id TEXT NOT NULL, version INTEGER NOT NULL, answers_json TEXT NOT NULL,
              content_hash TEXT NOT NULL, schema_version TEXT NOT NULL, created_at TEXT NOT NULL,
              PRIMARY KEY(profile_id, version), FOREIGN KEY(profile_id) REFERENCES advisor_profiles(profile_id));
            CREATE TABLE IF NOT EXISTS advisor_risk_assessments(
              profile_id TEXT NOT NULL, profile_version INTEGER NOT NULL, assessment_json TEXT NOT NULL,
              model_version TEXT NOT NULL, created_at TEXT NOT NULL,
              PRIMARY KEY(profile_id, profile_version));
            CREATE TABLE IF NOT EXISTS advisor_drafts(
              draft_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, current_step INTEGER NOT NULL,
              answers_json TEXT NOT NULL, updated_at TEXT NOT NULL);
            """)

    def save_draft(self, draft_id: str, owner_id: str, step: int, answers: dict[str, Any], now: str) -> dict:
        with self._connect() as conn:
            conn.execute("""INSERT INTO advisor_drafts VALUES(?,?,?,?,?)
              ON CONFLICT(draft_id) DO UPDATE SET current_step=excluded.current_step,
              answers_json=excluded.answers_json, updated_at=excluded.updated_at
              WHERE advisor_drafts.owner_id=excluded.owner_id""",
              (draft_id, owner_id, step, json.dumps(answers, ensure_ascii=False, sort_keys=True), now))
            row = conn.execute("SELECT * FROM advisor_drafts WHERE draft_id=? AND owner_id=?", (draft_id, owner_id)).fetchone()
        if not row: raise PermissionError("draft owner mismatch")
        return dict(row)

    def get_draft(self, draft_id: str, owner_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM advisor_drafts WHERE draft_id=? AND owner_id=?", (draft_id, owner_id)).fetchone()
        return dict(row) if row else None

    def get_profile(self, profile_id: str, owner_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("""SELECT p.*, v.answers_json, v.created_at version_created_at,
              a.assessment_json FROM advisor_profiles p
              JOIN advisor_profile_versions v ON v.profile_id=p.profile_id AND v.version=p.current_version
              LEFT JOIN advisor_risk_assessments a ON a.profile_id=p.profile_id AND a.profile_version=p.current_version
              WHERE p.profile_id=? AND p.owner_id=? AND p.deleted_at IS NULL AND v.schema_version='advisor_profile_v3_hk'""", (profile_id, owner_id)).fetchone()
        return dict(row) if row else None

    def get_current_profile(self, owner_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("""SELECT profile_id FROM advisor_profiles
              WHERE owner_id=? AND deleted_at IS NULL AND profile_id IN (SELECT profile_id FROM advisor_profile_versions WHERE schema_version='advisor_profile_v3_hk') ORDER BY updated_at DESC, profile_id DESC LIMIT 1""", (owner_id,)).fetchone()
        return self.get_profile(row["profile_id"], owner_id) if row else None

    def save_profile(self, profile_id: str, owner_id: str, answers_json: str, content_hash: str,
                     now: str, expected_version: int | None) -> dict:
        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM advisor_profiles WHERE profile_id=?", (profile_id,)).fetchone()
            if existing and existing["owner_id"] != owner_id: raise PermissionError("profile owner mismatch")
            if existing and existing["deleted_at"] is not None: raise ValueError("profile deleted")
            if existing and expected_version is not None and expected_version != existing["current_version"]:
                raise VersionConflictError(f"expected version {expected_version}, current version {existing['current_version']}")
            if existing and existing["content_hash"] == content_hash and existing["current_version"] == 1:
                return self.get_profile(profile_id, owner_id) or {}
            version = 1
            if not existing:
                conn.execute("INSERT INTO advisor_profiles VALUES(?,?,?,?,?,?,NULL)",
                    (profile_id, owner_id, version, content_hash, now, now))
            else:
                conn.execute("UPDATE advisor_profiles SET current_version=?,content_hash=?,updated_at=? WHERE profile_id=?",
                    (version, content_hash, now, profile_id))
            conn.execute("""INSERT INTO advisor_profile_versions VALUES(?,?,?,?,?,?)
              ON CONFLICT(profile_id,version) DO UPDATE SET answers_json=excluded.answers_json,
              content_hash=excluded.content_hash,schema_version=excluded.schema_version,created_at=excluded.created_at""",
                (profile_id, version, answers_json, content_hash, "advisor_profile_v3_hk", now))
            conn.execute("DELETE FROM advisor_risk_assessments WHERE profile_id=?", (profile_id,))
        return self.get_profile(profile_id, owner_id) or {}

    def save_assessment(self, profile_id: str, version: int, payload: str, model_version: str, now: str) -> None:
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO advisor_risk_assessments VALUES(?,?,?,?,?)",
                (profile_id, version, payload, model_version, now))

    def delete_profile(self, profile_id: str, owner_id: str, now: str) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM advisor_profiles WHERE profile_id=? AND owner_id=? AND deleted_at IS NULL", (profile_id, owner_id)).fetchone()
            if not row: return False
            conn.execute("UPDATE advisor_profiles SET deleted_at=?,updated_at=? WHERE profile_id=?", (now, now, profile_id))
            conn.execute("UPDATE advisor_profile_versions SET answers_json='{}' WHERE profile_id=?", (profile_id,))
        return True
