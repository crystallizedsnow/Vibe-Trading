from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from .ranges import RANGES, RANGES_V1, RANGES_V2, midpoint


class RiskLevel(str, Enum):
    conservative = "conservative"
    cautious = "cautious"
    balanced = "balanced"
    growth = "growth"
    aggressive = "aggressive"


class Severity(str, Enum):
    warning = "warning"
    needs_confirmation = "needs_confirmation"
    blocking = "blocking"


class ProfileAnswers(BaseModel):
    selected_ranges: dict[str, str] = Field(default_factory=dict)
    range_version: str | None = None
    age_band: Literal["18-29", "30-44", "45-59", "60+"]
    investment_experience_years: float | None = Field(default=None, ge=0, le=80)
    annual_income_hkd: float | None = Field(default=None, gt=0, le=1_000_000_000)
    annual_income_usd: float | None = Field(default=None, gt=0, le=1_000_000_000)
    household_members: int | None = Field(default=None, ge=1, le=30)
    emergency_fund_months: float | None = Field(default=None, ge=0, le=120)
    investable_amount_hkd: float | None = Field(default=None, gt=0, le=1_000_000_000)
    cash_needed_within_12_months_hkd: float | None = Field(default=None, ge=0, le=1_000_000_000)
    investable_amount_usd: float | None = Field(default=None, gt=0, le=1_000_000_000)
    cash_needed_within_12_months_usd: float | None = Field(default=None, ge=0, le=1_000_000_000)
    horizon_years: float | None = Field(default=None, gt=0, le=100)
    max_acceptable_loss_pct: float | None = Field(default=None, ge=0, le=100)
    market_drop_reaction: Literal["sell_all", "reduce", "hold", "buy_more"]
    objective: Literal["capital_preservation", "income", "balanced_growth", "long_term_growth"]
    target_return_pct: float | None = Field(default=None, ge=0, le=100)
    accepts_etf: bool
    accepts_individual_stocks: bool
    preferred_industries: list[str] = Field(default_factory=list, max_length=30)
    excluded_industries: list[str] = Field(default_factory=list, max_length=30)
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="before")
    @classmethod
    def normalize_ranges(cls, values: Any) -> Any:
        if not isinstance(values, dict):
            return values
        values = values.copy()
        selected = dict(values.get("selected_ranges") or {})
        version = values.get("range_version") or "advisor_ranges_v3"
        for field in RANGES:
            if isinstance(values.get(field), str):
                band = values[field]
                try:
                    midpoint(field, band, version)
                except ValueError:
                    if field == "annual_income_usd" and not values.get("range_version"):
                        version = next((old for old in ("advisor_ranges_v2", "advisor_ranges_v1")
                            if any(key == band for key, _, _ in (RANGES_V2 if old.endswith("v2") else RANGES_V1)[field])), version)
                    midpoint(field, band, version)
                values[field] = None
                selected[field] = band
            elif field in selected:
                midpoint(field, selected[field], version)
                values[field] = None
        values["selected_ranges"] = selected
        if selected:
            values["range_version"] = version
        return values

    def value_for_risk(self, field: str) -> float | None:
        if field in self.selected_ranges:
            return midpoint(field, self.selected_ranges[field], self.range_version or "advisor_ranges_v1")
        return getattr(self, field)

    @model_validator(mode="after")
    def validate_preferences(self):
        if not self.accepts_etf and not self.accepts_individual_stocks:
            raise ValueError("at least one of ETF or individual stocks must be accepted")
        overlap = set(self.preferred_industries) & set(self.excluded_industries)
        if overlap:
            raise ValueError(f"preferred and excluded industries overlap: {', '.join(sorted(overlap))}")
        for field in ("investment_experience_years", "emergency_fund_months", "horizon_years", "max_acceptable_loss_pct"):
            if self.value_for_risk(field) is None:
                raise ValueError(f"missing {field}")
        usd = tuple(self.value_for_risk(field) for field in ("annual_income_usd", "investable_amount_usd", "cash_needed_within_12_months_usd"))
        hkd = (self.annual_income_hkd, self.investable_amount_hkd, self.cash_needed_within_12_months_hkd)
        if not (all(v is not None for v in usd) and all(v is None for v in hkd)) and not (
            all(v is not None for v in hkd) and all(v is None for v in usd)
        ):
            raise ValueError("provide all monetary fields in USD or all in HKD, never mixed")
        return self


class RiskReason(BaseModel):
    code: str
    severity: Severity
    message: str
    field_paths: list[str] = Field(default_factory=list)
    remediation: list[str] = Field(default_factory=list)


class RiskAssessment(BaseModel):
    household_income_per_member_usd: float | None = None
    willingness: int = Field(ge=0, le=100)
    capacity: int = Field(ge=0, le=100)
    need: int = Field(ge=0, le=100)
    final_level: RiskLevel
    blocked: bool
    reasons: list[RiskReason]
    model_version: str = "advisor_risk_v1"


class ProfileRecord(BaseModel):
    profile_id: str
    owner_id: str
    version: int
    answers: ProfileAnswers
    content_hash: str
    created_at: str
    updated_at: str
    assessment: RiskAssessment | None = None


class DraftRecord(BaseModel):
    draft_id: str
    owner_id: str
    current_step: int = Field(ge=0, le=8)
    answers: dict[str, Any]
    updated_at: str


class QuestionnaireField(BaseModel):
    name: str
    type: str
    label: str
    help: str = ""
    required: bool = True
    options: list[dict[str, str]] = Field(default_factory=list)
    min: float | None = None
    max: float | None = None


class QuestionnaireStep(BaseModel):
    id: str
    title: str
    description: str
    fields: list[QuestionnaireField]


class QuestionnaireDefinition(BaseModel):
    schema_version: str
    steps: list[QuestionnaireStep]
