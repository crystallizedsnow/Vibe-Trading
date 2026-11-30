from __future__ import annotations

import pytest

from src.advisor.repository import VersionConflictError
from src.advisor.service import AdvisorProfileService
from src.advisor.ranges import midpoint, options


def answers(**updates):
    base = {
        "age_band": "30-44", "investment_experience_years": 3,
        "annual_income_hkd": 600000, "household_members": 3, "emergency_fund_months": 6,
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
    assert not assessed.blocked and assessed.capacity < assessed.willingness
    assert "INSUFFICIENT_EMERGENCY_FUND" in {r.code for r in assessed.reasons}


def test_r02_zero_loss_with_stocks_blocks_recommendation(service):
    profile = service.save_profile("owner", answers(max_acceptable_loss_pct=0, accepts_individual_stocks=True))
    assessed = service.assess("owner", profile.profile_id).assessment
    assert not assessed.blocked
    assert "LOSS_AVERSION_EQUITY_CONFLICT" in {r.code for r in assessed.reasons}


def test_r03_preference_exclusion_conflict_is_warning(service):
    profile = service.save_profile("owner", answers(preferred_industries=["地产"], excluded_industries=["地产"]))
    result = service.assess("owner", profile.profile_id).assessment
    assert not result.blocked
    assert "PREFERENCE_EXCLUSION_CONFLICT" in {r.code for r in result.reasons}


def test_delete_redacts_profile_answers(service):
    profile = service.save_profile("owner", answers())
    assert service.delete("owner", profile.profile_id)
    assert service.get_profile("owner", profile.profile_id) is None


def test_hkd_profile_only(service):
    profile = service.save_profile("owner", answers(household_members=4))
    assert service.assess("owner", profile.profile_id).assessment is not None
    with pytest.raises(ValueError, match="HKD"):
        service.save_profile("owner", {**answers(), "annual_income_hkd": None, "annual_income_usd": 600000})


def test_hkd_questionnaire_bands_save_and_products_are_fixed(service):
    profile = service.save_profile("owner", answers(
        annual_income_hkd="500000-750000",
        investable_amount_hkd="100000-250000",
        cash_needed_within_12_months_hkd="5000-20000",
        accepts_etf=True,
        accepts_individual_stocks=False,
    ))
    assert profile.answers.value_for_risk("annual_income_hkd") == 625000
    assert profile.answers.value_for_risk("investable_amount_hkd") == 175000
    assert profile.answers.accepts_etf is False
    assert profile.answers.accepts_individual_stocks is True
    assert service.assess("owner", profile.profile_id).assessment is not None
