from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.advisor.questionnaire import QUESTIONNAIRE
from src.advisor.repository import VersionConflictError
from src.advisor.service import AdvisorProfileService
from src.api.security import require_auth, require_settings_write_auth
from src.config.paths import get_runtime_root

_service: AdvisorProfileService | None = None


def advisor_enabled() -> bool:
    return os.getenv("VT_ADVISOR_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}


def get_advisor_service() -> AdvisorProfileService:
    global _service
    if _service is None: _service = AdvisorProfileService(get_runtime_root() / "advisor.db")
    return _service


def _data(value: Any): return {"data": value, "error": None, "meta": {"schema_version": "advisor_profile_v3_hk"}}


class DraftRequest(BaseModel):
    draft_id: str | None = None
    current_step: int = Field(ge=0, le=8)
    answers: dict[str, Any] = Field(default_factory=dict)


class ProfileRequest(BaseModel):
    profile_id: str | None = None
    expected_version: int | None = Field(default=None, ge=1)
    answers: dict[str, Any]


def register_advisor_routes(app: FastAPI) -> None:
    if not advisor_enabled(): return

    @app.get("/api/advisor/questionnaire", dependencies=[Depends(require_auth)])
    async def questionnaire(): return _data(QUESTIONNAIRE.model_dump(mode="json"))

    @app.post("/api/advisor/drafts", dependencies=[Depends(require_settings_write_auth)])
    async def save_draft(payload: DraftRequest):
        return _data(get_advisor_service().save_draft("local", payload.answers, payload.current_step, payload.draft_id).model_dump(mode="json"))

    @app.get("/api/advisor/drafts/{draft_id}", dependencies=[Depends(require_auth)])
    async def get_draft(draft_id: str):
        draft = get_advisor_service().get_draft("local", draft_id)
        if not draft: raise HTTPException(404, detail="draft not found")
        return _data(draft.model_dump(mode="json"))

    @app.post("/api/advisor/profiles", dependencies=[Depends(require_settings_write_auth)])
    async def create_profile(payload: ProfileRequest):
        try: record = get_advisor_service().save_profile("local", payload.answers, payload.profile_id, payload.expected_version)
        except ValueError as exc: raise HTTPException(422, detail=str(exc)) from exc
        except VersionConflictError as exc: raise HTTPException(409, detail=str(exc)) from exc
        return _data(record.model_dump(mode="json"))

    @app.get("/api/advisor/profile", dependencies=[Depends(require_auth)])
    async def current_profile():
        record = get_advisor_service().get_current_profile("local")
        return _data(record.model_dump(mode="json") if record else None)

    @app.get("/api/advisor/profiles/{profile_id}", dependencies=[Depends(require_auth)])
    async def get_profile(profile_id: str):
        record = get_advisor_service().get_profile("local", profile_id)
        if not record: raise HTTPException(404, detail="profile not found")
        return _data(record.model_dump(mode="json"))

    @app.put("/api/advisor/profiles/{profile_id}", dependencies=[Depends(require_settings_write_auth)])
    async def update_profile(profile_id: str, payload: ProfileRequest):
        if payload.expected_version is None: raise HTTPException(422, detail="expected_version is required")
        try: record = get_advisor_service().save_profile("local", payload.answers, profile_id, payload.expected_version)
        except VersionConflictError as exc: raise HTTPException(409, detail=str(exc)) from exc
        except ValueError as exc: raise HTTPException(422, detail=str(exc)) from exc
        return _data(record.model_dump(mode="json"))

    @app.post("/api/advisor/profiles/{profile_id}/assess", dependencies=[Depends(require_settings_write_auth)])
    async def assess(profile_id: str):
        try: record = get_advisor_service().assess("local", profile_id)
        except KeyError as exc: raise HTTPException(404, detail="profile not found") from exc
        return _data(record.model_dump(mode="json"))

    @app.delete("/api/advisor/profiles/{profile_id}", dependencies=[Depends(require_settings_write_auth)])
    async def delete_profile(profile_id: str):
        if not get_advisor_service().delete("local", profile_id): raise HTTPException(404, detail="profile not found")
        return _data({"deleted": True, "profile_id": profile_id})
