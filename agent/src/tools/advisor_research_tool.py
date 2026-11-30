"""Investor-profile access for the personalized Hong Kong research workflow."""
from __future__ import annotations
import json
from src.agent.tools import BaseTool
from src.advisor.service import AdvisorProfileService
from src.config.paths import get_runtime_root

def _result(action):
    try:
        return json.dumps({"ok": True, "data": action()}, ensure_ascii=False)
    except (ValueError, KeyError, TypeError, FileNotFoundError) as exc:
        return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)


class GetInvestorProfileTool(BaseTool):
    name = "get_investor_profile"
    description = (
        "First step for any request about the user's own investment plan, return target, "
        "stock choices, or personalized research. Read the current Hong Kong investor "
        "profile. Returns status=missing or assessment_required with the questionnaire "
        "URL when it is not ready; otherwise returns goal, risk, horizon, cash needs, "
        "exclusions, and assessment warnings. Does not screen securities."
    )
    parameters = {"type": "object", "properties": {}}
    repeatable = True

    def execute(self, **kwargs):
        def run():
            profile = AdvisorProfileService(
                get_runtime_root() / "advisor.db"
            ).get_current_profile("local")
            if profile is None:
                return {
                    "status": "missing",
                    "profile_url": "/advisor/edit",
                    "message": "请先填写港股投资画像并完成风险评估，完成后重新发送请求。",
                }
            if profile.assessment is None:
                return {
                    "status": "assessment_required",
                    "profile_id": profile.profile_id,
                    "profile_version": profile.version,
                    "profile_url": "/advisor/edit",
                    "message": "画像尚未完成风险评估，请完成后重新发送请求。",
                }
            answers = profile.answers
            fields = (
                "annual_income_hkd", "investable_amount_hkd",
                "cash_needed_within_12_months_hkd", "investment_experience_years",
                "emergency_fund_months", "horizon_years",
                "max_acceptable_loss_pct", "target_return_pct",
            )
            values = {field: answers.value_for_risk(field) for field in fields}
            return {
                "status": "ready",
                "profile_id": profile.profile_id,
                "profile_version": profile.version,
                "market": "HK",
                "values": values,
                "objective": answers.objective,
                "market_drop_reaction": answers.market_drop_reaction,
                "preferred_industries": answers.preferred_industries,
                "excluded_industries": answers.excluded_industries,
                "excluded_symbols": answers.excluded_symbols,
                "assessment": profile.assessment.model_dump(mode="json"),
            }
        return _result(run)
