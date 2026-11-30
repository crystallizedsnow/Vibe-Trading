from __future__ import annotations

from fastapi import FastAPI

from src.api import advisor_routes
from src.advisor.questionnaire import QUESTIONNAIRE


def test_advisor_route_contract_is_registered_when_enabled(monkeypatch):
    monkeypatch.setenv("VT_ADVISOR_ENABLED", "true")
    app = FastAPI()
    advisor_routes.register_advisor_routes(app)
    contracts = {(method, route.path) for route in app.routes for method in (route.methods or set())}
    assert ("GET", "/api/advisor/questionnaire") in contracts
    assert ("POST", "/api/advisor/drafts") in contracts
    assert ("POST", "/api/advisor/profiles") in contracts
    assert ("PUT", "/api/advisor/profiles/{profile_id}") in contracts
    assert ("POST", "/api/advisor/profiles/{profile_id}/assess") in contracts
    assert ("DELETE", "/api/advisor/profiles/{profile_id}") in contracts


def test_feature_flag_off_registers_no_advisor_routes(monkeypatch):
    monkeypatch.setenv("VT_ADVISOR_ENABLED", "false")
    app = FastAPI()
    advisor_routes.register_advisor_routes(app)
    assert not any(route.path.startswith("/api/advisor") for route in app.routes)


def test_api_payload_contract_requires_expected_version_for_update_shape():
    payload = advisor_routes.ProfileRequest(expected_version=3, answers={"age_band": "30-44"})
    assert payload.expected_version == 3
    assert payload.answers == {"age_band": "30-44"}


def test_questionnaire_does_not_ask_for_fixed_product_acceptance():
    assert len(QUESTIONNAIRE.steps) == 8
    assert "assets" not in {step.id for step in QUESTIONNAIRE.steps}
