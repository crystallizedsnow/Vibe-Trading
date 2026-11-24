from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.advisor.questionnaire import QUESTIONNAIRE
from src.advisor.repository import VersionConflictError
from src.advisor.service import AdvisorProfileService
from src.advisor.research import StockResearchService
from src.api.security import require_auth, require_settings_write_auth
from src.config.paths import get_runtime_root

_service: AdvisorProfileService | None = None


def advisor_enabled() -> bool:
    return os.getenv("VT_ADVISOR_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}


def get_advisor_service() -> AdvisorProfileService:
    global _service
    if _service is None: _service = AdvisorProfileService(get_runtime_root() / "advisor.db")
    return _service


def _data(value: Any): return {"data": value, "error": None, "meta": {"schema_version": "advisor_profile_v2_us"}}


class DraftRequest(BaseModel):
    draft_id: str | None = None
    current_step: int = Field(ge=0, le=8)
    answers: dict[str, Any] = Field(default_factory=dict)


class ProfileRequest(BaseModel):
    profile_id: str | None = None
    expected_version: int | None = Field(default=None, ge=1)
    answers: dict[str, Any]


class ScreenRequest(BaseModel):
    profile_id: str
    profile_version: int
    as_of: str | None = None
    universe_version: str = "us_common_stock_v1"
    max_candidates: int = Field(default=10, ge=1, le=10)


class SnapshotRequest(BaseModel):
    symbol: str
    profile_id: str
    profile_version: int
    evidence_refs: dict[str, str]
    source_run_id: str | None = None
    as_of: str | None = None


def get_research_service() -> StockResearchService:
    from src.tools import build_registry

    registry = build_registry(include_shell_tools=False)
    return StockResearchService(get_advisor_service(), get_runtime_root() / "advisor_research",
                                lambda name, params: registry.execute(name, params))


def register_advisor_routes(app: FastAPI) -> None:
    if not advisor_enabled(): return

    @app.post("/api/advisor/screen-us-stocks", dependencies=[Depends(require_auth)])
    async def screen_us_stocks(payload: ScreenRequest):
        try:
            return _data(get_research_service().screen_us_stocks("local", **payload.model_dump()))
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(422, detail=str(exc)) from exc

    @app.post("/api/advisor/stock-research-snapshot", dependencies=[Depends(require_auth)])
    async def build_stock_research_snapshot(payload: SnapshotRequest):
        try:
            return _data(get_research_service().build_stock_research_snapshot("local", **payload.model_dump()))
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(422, detail=str(exc)) from exc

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
