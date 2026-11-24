"""Validated, immutable inputs for personalized US equity research."""

from __future__ import annotations

from dataclasses import dataclass

from .models import ProfileRecord


MAPPING_VERSION = "advisor_us_mapping_v1"


@dataclass(frozen=True)
class ResearchPreferences:
    market: str
    risk_level: str
    investment_horizon: str
    objectives: tuple[str, ...]
    preferred_sectors: tuple[str, ...]
    excluded_sectors: tuple[str, ...]
    profile_id: str
    profile_version: int
    content_hash: str
    mapping_version: str = MAPPING_VERSION


def map_research_preferences(profile: ProfileRecord) -> ResearchPreferences:
    """Map saved answers only; never turn questionnaire midpoints into limits."""
    if profile.assessment is None:
        raise ValueError("risk assessment required")
    if profile.assessment.blocked:
        raise ValueError("risk assessment blocked")
    if not profile.answers.accepts_individual_stocks:
        raise ValueError("individual stocks not accepted")
    risk = {
        "conservative": "low", "cautious": "low", "balanced": "medium",
        "growth": "high", "aggressive": "high",
    }[profile.assessment.final_level.value]
    years = profile.answers.value_for_risk("horizon_years")
    if years is None:
        raise ValueError("investment horizon required")
    horizon = "short" if years < 1 else "medium" if years < 3 else "long"
    objective = {
        "income": "dividend", "balanced_growth": "growth",
        "long_term_growth": "growth", "capital_preservation": "capital_preservation",
    }[profile.answers.objective]
    return ResearchPreferences(
        market="US", risk_level=risk, investment_horizon=horizon,
        objectives=(objective,),
        preferred_sectors=tuple(profile.answers.preferred_industries),
        excluded_sectors=tuple(profile.answers.excluded_industries),
        profile_id=profile.profile_id, profile_version=profile.version,
        content_hash=profile.content_hash,
    )
