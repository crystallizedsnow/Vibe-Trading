"""Agent facing personalized research tools bound to the local session owner."""

from __future__ import annotations

import json

from src.agent.tools import BaseTool
from src.config.paths import get_runtime_root


def _service():
    from src.advisor.research import StockResearchService
    from src.advisor.service import AdvisorProfileService
    from src.tools import build_registry

    root = get_runtime_root()
    registry = build_registry(include_shell_tools=False)
    return StockResearchService(AdvisorProfileService(root / "advisor.db"),
                                root / "advisor_research",
                                lambda name, params: registry.execute(name, params))


class ScreenUsStocksTool(BaseTool):
    name = "screen_us_stocks"
    description = "Screen a frozen local user's saved profile against the versioned US common-stock universe."
    parameters = {"type": "object", "properties": {
        "profile_id": {"type": "string"}, "profile_version": {"type": "integer"},
        "as_of": {"type": "string"}, "universe_version": {"type": "string"},
        "max_candidates": {"type": "integer"}},
        "required": []}
    repeatable = True

    def execute(self, **kwargs):
        try:
            allowed = {k: kwargs[k] for k in ("profile_id", "profile_version", "as_of", "universe_version", "max_candidates") if k in kwargs}
            service = _service()
            current = service.advisor.get_current_profile("local")
            if current is None:
                raise ValueError("saved profile required")
            allowed.setdefault("profile_id", current.profile_id)
            allowed.setdefault("profile_version", current.version)
            result = service.screen_us_stocks("local", **allowed)
            return json.dumps({"ok": True, "data": result}, ensure_ascii=False)
        except (ValueError, KeyError, PermissionError) as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)


class BuildStockResearchSnapshotTool(BaseTool):
    name = "build_stock_research_snapshot"
    description = "Validate canonical US stock identity and build a sourced single-stock snapshot for a saved profile."
    parameters = {"type": "object", "properties": {
        "symbol": {"type": "string"}, "profile_id": {"type": "string"},
        "profile_version": {"type": "integer"}, "source_run_id": {"type": "string"},
        "as_of": {"type": "string"}, "evidence_refs": {"type": "object", "additionalProperties": {"type": "string"}}},
        "required": ["symbol", "profile_id", "profile_version"]}
    repeatable = True

    def execute(self, **kwargs):
        try:
            allowed = {k: kwargs[k] for k in ("symbol", "profile_id", "profile_version", "source_run_id", "as_of", "evidence_refs") if k in kwargs}
            result = _service().build_stock_research_snapshot("local", **allowed)
            return json.dumps({"ok": True, "data": result}, ensure_ascii=False)
        except (ValueError, KeyError, FileNotFoundError, PermissionError) as exc:
            return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
