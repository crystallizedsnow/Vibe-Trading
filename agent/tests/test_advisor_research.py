"""Investor-profile access used by Hong Kong personalized research."""
import json
from pathlib import Path
from src.advisor.service import AdvisorProfileService
from src.tools.advisor_research_tool import GetInvestorProfileTool


def test_profile_tool_exposes_assessed_values_without_screening(tmp_path, monkeypatch):
    monkeypatch.setattr("src.tools.advisor_research_tool.get_runtime_root", lambda: tmp_path)
    tool = GetInvestorProfileTool()
    missing = json.loads(tool.execute())
    assert missing["ok"] is True
    assert missing["data"] == {
        "status": "missing",
        "profile_url": "/advisor/edit",
        "message": "请先填写港股投资画像并完成风险评估，完成后重新发送请求。",
    }

    service = AdvisorProfileService(tmp_path / "advisor.db")
    profile = service.save_profile("local", {
        "age_band": "30-44", "investment_experience_years": "1-3",
        "annual_income_hkd": "500000-750000", "household_members": 2,
        "emergency_fund_months": "3-6",
        "investable_amount_hkd": "5000-20000",
        "cash_needed_within_12_months_hkd": "0",
        "horizon_years": "3-5", "max_acceptable_loss_pct": "10-20",
        "market_drop_reaction": "hold", "objective": "balanced_growth",
        "accepts_individual_stocks": True,
    })
    incomplete = json.loads(tool.execute())
    assert incomplete["data"]["status"] == "assessment_required"
    assert incomplete["data"]["profile_url"] == "/advisor/edit"

    service.assess("local", profile.profile_id)
    result = json.loads(tool.execute())
    assert result["ok"] is True
    assert result["data"]["status"] == "ready"
    assert result["data"]["values"]["investable_amount_hkd"] == 12500.0
    assert result["data"]["assessment"]["final_level"]
    assert "ranking" not in result["data"]


def test_personalized_skill_requires_candidates_for_broad_investment_request():
    skill = Path("agent/src/skills/personalized-hk-stock-research/SKILL.md").read_text()
    assert "我该如何投资？" in skill
    assert "不得只给资金分层" in skill
    assert 'screen_market(market="hk", sort_by="amount", top_n=300)' in skill
