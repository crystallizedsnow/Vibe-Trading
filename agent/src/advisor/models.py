from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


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
    age_band: Literal["18-29", "30-44", "45-59", "60+"]
    investment_experience_years: int = Field(ge=0, le=80)
    annual_income_hkd: float = Field(gt=0, le=1_000_000_000)
    emergency_fund_months: float = Field(ge=0, le=120)
    investable_amount_hkd: float = Field(gt=0, le=1_000_000_000)
    cash_needed_within_12_months_hkd: float = Field(ge=0, le=1_000_000_000)
    horizon_years: float = Field(gt=0, le=100)
    max_acceptable_loss_pct: float = Field(ge=0, le=100)
    market_drop_reaction: Literal["sell_all", "reduce", "hold", "buy_more"]
    objective: Literal["capital_preservation", "income", "balanced_growth", "long_term_growth"]
    target_return_pct: float | None = Field(default=None, ge=0, le=100)
    accepts_etf: bool
    accepts_individual_stocks: bool
    preferred_industries: list[str] = Field(default_factory=list, max_length=30)
    excluded_industries: list[str] = Field(default_factory=list, max_length=30)
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def validate_preferences(self):
        if not self.accepts_etf and not self.accepts_individual_stocks:
            raise ValueError("at least one of ETF or individual stocks must be accepted")
        return self


class RiskReason(BaseModel):
    code: str
    severity: Severity
    message: str
    field_paths: list[str] = Field(default_factory=list)
    remediation: list[str] = Field(default_factory=list)


class RiskAssessment(BaseModel):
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
