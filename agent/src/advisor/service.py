from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import DraftRecord, ProfileAnswers, ProfileRecord, RiskAssessment
from .repository import AdvisorRepository
from .risk_profile import assess_risk


def _now() -> str: return datetime.now(timezone.utc).isoformat()


class AdvisorProfileService:
    def __init__(self, db_path: Path): self.repo = AdvisorRepository(db_path)

    def save_draft(self, owner_id: str, answers: dict[str, Any], step: int, draft_id: str | None = None) -> DraftRecord:
        draft_id = draft_id or str(uuid.uuid4())
        row = self.repo.save_draft(draft_id, owner_id, step, answers, _now())
        return DraftRecord(draft_id=row["draft_id"], owner_id=row["owner_id"], current_step=row["current_step"],
            answers=json.loads(row["answers_json"]), updated_at=row["updated_at"])

    def get_draft(self, owner_id: str, draft_id: str) -> DraftRecord | None:
        row = self.repo.get_draft(draft_id, owner_id)
        return None if not row else DraftRecord(draft_id=row["draft_id"], owner_id=row["owner_id"],
            current_step=row["current_step"], answers=json.loads(row["answers_json"]), updated_at=row["updated_at"])

    def save_profile(self, owner_id: str, answers_raw: dict[str, Any], profile_id: str | None = None,
                     expected_version: int | None = None) -> ProfileRecord:
        # This questionnaire researches individual HK stocks only. Product
        # acceptance is a fixed feature constraint, not another user step.
        answers = ProfileAnswers.model_validate({**answers_raw,
            "accepts_etf": False, "accepts_individual_stocks": True})
        if answers.value_for_risk("annual_income_hkd") is not None and answers.household_members is None:
            raise ValueError("household_members is required for HKD household income")
        canonical = json.dumps(answers.model_dump(mode="json"), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode()).hexdigest()
        current = self.repo.get_current_profile(owner_id)
        active_id = current["profile_id"] if current else (profile_id or str(uuid.uuid4()))
        row = self.repo.save_profile(active_id, owner_id, canonical, digest, _now(), expected_version)
        return self._record(row)

    def get_current_profile(self, owner_id: str) -> ProfileRecord | None:
        row = self.repo.get_current_profile(owner_id)
        return self._record(row) if row else None

    def get_profile(self, owner_id: str, profile_id: str) -> ProfileRecord | None:
        row = self.repo.get_profile(profile_id, owner_id)
        return None if not row else self._record(row)

    def assess(self, owner_id: str, profile_id: str) -> ProfileRecord:
        profile = self.get_profile(owner_id, profile_id)
        if not profile: raise KeyError(profile_id)
        assessment = assess_risk(profile.answers)
        self.repo.save_assessment(profile_id, profile.version, assessment.model_dump_json(), assessment.model_version, _now())
        profile.assessment = assessment
        return profile

    def delete(self, owner_id: str, profile_id: str) -> bool:
        return self.repo.delete_profile(profile_id, owner_id, _now())

    @staticmethod
    def _record(row: dict) -> ProfileRecord:
        assessment = RiskAssessment.model_validate_json(row["assessment_json"]) if row.get("assessment_json") else None
        return ProfileRecord(profile_id=row["profile_id"], owner_id=row["owner_id"], version=row["current_version"],
            answers=ProfileAnswers.model_validate_json(row["answers_json"]), content_hash=row["content_hash"],
            created_at=row["created_at"], updated_at=row["updated_at"], assessment=assessment)
