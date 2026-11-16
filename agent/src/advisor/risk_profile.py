from __future__ import annotations

from .models import ProfileAnswers, RiskAssessment, RiskLevel, RiskReason, Severity


def _band(score: int) -> RiskLevel:
    if score < 20: return RiskLevel.conservative
    if score < 40: return RiskLevel.cautious
    if score < 60: return RiskLevel.balanced
    if score < 80: return RiskLevel.growth
    return RiskLevel.aggressive


def assess_risk(a: ProfileAnswers) -> RiskAssessment:
    reaction = {"sell_all": 5, "reduce": 30, "hold": 65, "buy_more": 90}[a.market_drop_reaction]
    willingness = round(min(100, max(0, a.max_acceptable_loss_pct * 3 + reaction * .45)))
    capacity = 50
    capacity += min(20, int(a.horizon_years * 4))
    capacity += min(15, int(a.emergency_fund_months * 2.5))
    capacity += min(15, int(a.investment_experience_years * 3))
    liquidity_ratio = a.cash_needed_within_12_months_hkd / a.investable_amount_hkd
    capacity -= min(50, round(liquidity_ratio * 50))
    if a.age_band == "60+": capacity -= 10
    capacity = min(100, max(0, capacity))
    target = a.target_return_pct or 0
    need = min(100, round(target * 5 + (20 if a.objective == "long_term_growth" else 0)))
    reasons: list[RiskReason] = []

    if a.emergency_fund_months < 3:
        reasons.append(RiskReason(code="INSUFFICIENT_EMERGENCY_FUND", severity=Severity.blocking,
            message="应急资金不足三个月，暂不适合生成具体证券建议。", field_paths=["emergency_fund_months"],
            remediation=["先建立至少三个月应急资金", "降低本次可投资金额后重新评估"]))
    if a.cash_needed_within_12_months_hkd >= a.investable_amount_hkd:
        reasons.append(RiskReason(code="NEAR_TERM_LIQUIDITY_CONFLICT", severity=Severity.blocking,
            message="未来十二个月用款不低于可投资金额。", field_paths=["cash_needed_within_12_months_hkd", "investable_amount_hkd"],
            remediation=["减少投资金额", "延后投资计划"]))
    if a.max_acceptable_loss_pct == 0 and a.accepts_individual_stocks:
        reasons.append(RiskReason(code="LOSS_AVERSION_EQUITY_CONFLICT", severity=Severity.blocking,
            message="不能接受亏损与投资个股相冲突。", field_paths=["max_acceptable_loss_pct", "accepts_individual_stocks"],
            remediation=["取消个股偏好", "重新确认可承受亏损"]))
    overlap = sorted(set(a.preferred_industries) & set(a.excluded_industries))
    if overlap:
        reasons.append(RiskReason(code="PREFERENCE_EXCLUSION_CONFLICT", severity=Severity.blocking,
            message=f"行业同时出现在偏好与禁投列表：{', '.join(overlap)}", field_paths=["preferred_industries", "excluded_industries"],
            remediation=["从偏好或禁投列表中移除冲突行业"]))
    if target >= 12 and a.horizon_years < 3:
        reasons.append(RiskReason(code="HORIZON_RETURN_CONFLICT", severity=Severity.needs_confirmation,
            message="短期限与较高目标回报存在冲突。", field_paths=["horizon_years", "target_return_pct"],
            remediation=["延长投资期限", "降低目标回报"]))

    final_score = min(willingness, capacity)
    if any(r.severity == Severity.needs_confirmation for r in reasons): final_score = min(final_score, 39)
    blocked = any(r.severity == Severity.blocking for r in reasons)
    if blocked: final_score = min(final_score, 19)
    return RiskAssessment(willingness=willingness, capacity=capacity, need=need,
        final_level=_band(final_score), blocked=blocked, reasons=reasons)
