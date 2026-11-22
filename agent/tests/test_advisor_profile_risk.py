from __future__ import annotations

import pytest

from src.advisor.repository import VersionConflictError
from src.advisor.service import AdvisorProfileService
from src.advisor.ranges import midpoint, options


def answers(**updates):
    base = {
        "age_band": "30-44", "investment_experience_years": 3,
        "annual_income_hkd": 600000, "emergency_fund_months": 6,
        "investable_amount_hkd": 200000, "cash_needed_within_12_months_hkd": 20000,
        "horizon_years": 5, "max_acceptable_loss_pct": 20,
        "market_drop_reaction": "hold", "objective": "balanced_growth",
        "target_return_pct": 8, "accepts_etf": True, "accepts_individual_stocks": True,
        "preferred_industries": ["科技"], "excluded_industries": [], "notes": "",
    }
    base.update(updates)
    return base


@pytest.fixture
def service(tmp_path): return AdvisorProfileService(tmp_path / "advisor.db")


def test_p01_missing_required_profile_field_is_rejected(service):
    payload = answers(); payload.pop("horizon_years")
    with pytest.raises(ValueError): service.save_profile("owner", payload)


def test_p02_draft_resume_keeps_step_and_does_not_create_profile(service):
    draft = service.save_draft("owner", {"age_band": "30-44"}, 4)
    resumed = service.get_draft("owner", draft.draft_id)
    assert resumed and resumed.current_step == 4 and resumed.answers["age_band"] == "30-44"


def test_p03_stale_expected_version_does_not_overwrite(service):
    first = service.save_profile("owner", answers())
    second = service.save_profile("owner", answers(notes="new"), first.profile_id, 1)
    assert second.version == 1
    with pytest.raises(VersionConflictError):
        service.save_profile("owner", answers(notes="stale"), first.profile_id, 2)
    assert service.get_profile("owner", first.profile_id).answers.notes == "new"


def test_one_current_profile_per_owner(service):
    first = service.save_profile("owner", answers())
    service.assess("owner", first.profile_id)
    updated = service.save_profile("owner", answers(notes="changed"))
    assert updated.profile_id == first.profile_id
    assert updated.version == 1
    assert updated.assessment is None
    assert service.get_current_profile("owner").answers.notes == "changed"


def test_identical_profile_submission_is_idempotent(service):
    first = service.save_profile("owner", answers())
    same = service.save_profile("owner", answers(), first.profile_id, 1)
    assert same.version == 1 and same.content_hash == first.content_hash


def test_r01_high_willingness_low_capacity_is_capped_and_blocked(service):
    profile = service.save_profile("owner", answers(emergency_fund_months=1, max_acceptable_loss_pct=50,
        market_drop_reaction="buy_more", cash_needed_within_12_months_hkd=190000))
    assessed = service.assess("owner", profile.profile_id).assessment
    assert assessed.blocked and assessed.capacity < assessed.willingness
    assert "INSUFFICIENT_EMERGENCY_FUND" in {r.code for r in assessed.reasons}


def test_r02_zero_loss_with_stocks_blocks_recommendation(service):
    profile = service.save_profile("owner", answers(max_acceptable_loss_pct=0, accepts_individual_stocks=True))
    assessed = service.assess("owner", profile.profile_id).assessment
    assert assessed.blocked
    assert "LOSS_AVERSION_EQUITY_CONFLICT" in {r.code for r in assessed.reasons}


def test_r03_preference_exclusion_conflict_is_blocking(service):
    profile = service.save_profile("owner", answers(preferred_industries=["地产"], excluded_industries=["地产"]))
    assessed = service.assess("owner", profile.profile_id).assessment
    assert assessed.blocked
    assert "PREFERENCE_EXCLUSION_CONFLICT" in {r.code for r in assessed.reasons}


def test_delete_redacts_profile_answers(service):
    profile = service.save_profile("owner", answers())
    assert service.delete("owner", profile.profile_id)
    assert service.get_profile("owner", profile.profile_id) is None


def test_usd_profile_and_legacy_hkd_are_separate(service):
    usd = answers()
    usd["annual_income_usd"] = usd.pop("annual_income_hkd")
    usd["investable_amount_usd"] = usd.pop("investable_amount_hkd")
    usd["cash_needed_within_12_months_usd"] = usd.pop("cash_needed_within_12_months_hkd")
    usd["household_members"] = 4
    profile = service.save_profile("owner", usd)
    assert service.assess("owner", profile.profile_id).assessment is not None
    with pytest.raises(ValueError, match="never mixed"):
        service.save_profile("owner", {**usd, "annual_income_hkd": 1000})


def test_range_selection_keeps_band_and_uses_midpoint(service):
    usd = answers()
    usd["annual_income_usd"] = "500000-750000"
    usd["investable_amount_usd"] = "20000-50000"
    usd["cash_needed_within_12_months_usd"] = "5000-20000"
    usd["household_members"] = 3
    for key in ("annual_income_hkd", "investable_amount_hkd", "cash_needed_within_12_months_hkd"):
        usd.pop(key)
    usd["emergency_fund_months"] = "3-6"
    usd["investment_experience_years"] = "0-1"
    profile = service.save_profile("owner", usd)
    assert profile.answers.annual_income_usd is None
    assert profile.answers.emergency_fund_months is None
    assert profile.answers.value_for_risk("annual_income_usd") == 625000
    assert profile.answers.value_for_risk("emergency_fund_months") == 4.5
    assert profile.answers.investment_experience_years is None
    assert profile.answers.range_version == "advisor_ranges_v3"
    assert service.assess("owner", profile.profile_id).assessment.household_income_per_member_usd == 208333.33
    assert profile.answers.selected_ranges["investable_amount_usd"] == "20000-50000"
    assert service.assess("owner", profile.profile_id).assessment is not None
    with pytest.raises(ValueError, match="invalid range"):
        service.save_profile("owner", {**usd, "annual_income_usd": "bad"})


def test_income_range_labels_are_readable_without_changing_codes():
    income = options("annual_income_usd")
    assert {row["value"]: row["label"] for row in income}["3000000+"] == "300万以上"
    assert {row["value"]: row["label"] for row in income}["500000-750000"] == "50万–75万"
    assert midpoint("annual_income_usd", "50000-100000", "advisor_ranges_v1") == 75000
    assert midpoint("annual_income_usd", "50000-75000", "advisor_ranges_v2") == 62500
    investable = {row["value"]: row["label"] for row in options("investable_amount_usd")}
    assert investable["5000-20000"] == "0.5万–2万"
    assert investable["1-5000"] == "不足0.5万"
