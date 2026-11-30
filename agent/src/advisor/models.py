from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from .ranges import RANGES, midpoint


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
    household_members: int | None = Field(default=None, ge=1, le=30)
    emergency_fund_months: float | None = Field(default=None, ge=0, le=120)
    investable_amount_hkd: float | None = Field(default=None, gt=0, le=1_000_000_000)
    cash_needed_within_12_months_hkd: float | None = Field(default=None, ge=0, le=1_000_000_000)
    horizon_years: float | None = Field(default=None, gt=0, le=100)
    max_acceptable_loss_pct: float | None = Field(default=None, ge=0, le=100)
    market_drop_reaction: Literal["sell_all", "reduce", "hold", "buy_more"]
    objective: Literal["capital_preservation", "income", "balanced_growth", "long_term_growth"]
    target_return_pct: float | None = Field(default=None, ge=0, le=100)
    accepts_etf: bool = False
    accepts_individual_stocks: bool = True
    preferred_industries: list[str] = Field(default_factory=list, max_length=30)
    excluded_industries: list[str] = Field(default_factory=list, max_length=30)
    excluded_symbols: list[str] = Field(default_factory=list, max_length=30)
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="before")
    @classmethod
    def normalize_ranges(cls, values: Any) -> Any:
        if not isinstance(values, dict):
            return values
        values = values.copy()
        selected = dict(values.get("selected_ranges") or {})
        if isinstance(values.get("excluded_symbols"), str):
            values["excluded_symbols"] = [x.strip() for x in values["excluded_symbols"].split(",") if x.strip()]

        version = values.get("range_version") or "advisor_ranges_hk_v1"
        for field in RANGES:
            if isinstance(values.get(field), str):
                band = values[field]
                try:
                    midpoint(field, band, version)
                except ValueError:
                    raise ValueError(f"invalid HKD range for {field}")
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
            return midpoint(field, self.selected_ranges[field], self.range_version or "advisor_ranges_hk_v1")
        return getattr(self, field)

    @model_validator(mode="after")
    def validate_preferences(self):
        for field in ("investment_experience_years", "emergency_fund_months", "horizon_years", "max_acceptable_loss_pct"):
            if self.value_for_risk(field) is None:
                raise ValueError(f"missing {field}")
        if any(self.value_for_risk(field) is None for field in ("annual_income_hkd", "investable_amount_hkd", "cash_needed_within_12_months_hkd")):
            raise ValueError("all monetary fields must be in HKD")
        def canonical_hk(value: str) -> str:
            code = str(value).strip().upper().removesuffix(".HK")
            if not code.isdigit() or len(code) > 5:
                raise ValueError(f"invalid Hong Kong symbol: {value}")
            return f"{code.zfill(5)}.HK"

        self.excluded_symbols = sorted({canonical_hk(code) for code in self.excluded_symbols})
        return self


class RiskReason(BaseModel):
    code: str
    severity: Severity
    message: str
    field_paths: list[str] = Field(default_factory=list)
    remediation: list[str] = Field(default_factory=list)


class RiskAssessment(BaseModel):
    household_income_per_member_hkd: float | None = None
    willingness: int = Field(ge=0, le=100)
    capacity: int = Field(ge=0, le=100)
    need: int = Field(ge=0, le=100)
    final_level: RiskLevel
    blocked: bool
    reasons: list[RiskReason]
    model_version: str = "advisor_risk_hk_v1"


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
