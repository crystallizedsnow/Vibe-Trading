from __future__ import annotations

from .models import ProfileAnswers, RiskAssessment, RiskLevel, RiskReason, Severity


def _band(score: int) -> RiskLevel:
    if score < 20: return RiskLevel.conservative
    if score < 40: return RiskLevel.cautious
    if score < 60: return RiskLevel.balanced
    if score < 80: return RiskLevel.growth
    return RiskLevel.aggressive


def assess_risk(a: ProfileAnswers) -> RiskAssessment:
    investable = a.value_for_risk("investable_amount_usd") or a.investable_amount_hkd
    needed_usd = a.value_for_risk("cash_needed_within_12_months_usd")
    needed = needed_usd if needed_usd is not None else a.cash_needed_within_12_months_hkd
    currency = "usd" if a.value_for_risk("investable_amount_usd") is not None else "hkd"
    assert investable is not None and needed is not None
    experience = a.value_for_risk("investment_experience_years")
    emergency = a.value_for_risk("emergency_fund_months")
    horizon = a.value_for_risk("horizon_years")
    acceptable_loss = a.value_for_risk("max_acceptable_loss_pct")
    target_value = a.value_for_risk("target_return_pct")
    assert experience is not None and emergency is not None and horizon is not None and acceptable_loss is not None
    reaction = {"sell_all": 5, "reduce": 30, "hold": 65, "buy_more": 90}[a.market_drop_reaction]
    willingness = round(min(100, max(0, acceptable_loss * 3 + reaction * .45)))
    capacity = 50
    capacity += min(20, int(horizon * 4))
    capacity += min(15, int(emergency * 2.5))
    capacity += min(15, int(experience * 3))
    liquidity_ratio = needed / investable
    capacity -= min(50, round(liquidity_ratio * 50))
    if a.age_band == "60+": capacity -= 10
    capacity = min(100, max(0, capacity))
    target = target_value or 0
    need = min(100, round(target * 5 + (20 if a.objective == "long_term_growth" else 0)))
    reasons: list[RiskReason] = []

    if emergency < 3:
        reasons.append(RiskReason(code="INSUFFICIENT_EMERGENCY_FUND", severity=Severity.blocking,
            message="应急资金不足三个月，暂不适合生成具体证券建议。", field_paths=["emergency_fund_months"],
            remediation=["先建立至少三个月应急资金", "降低本次可投资金额后重新评估"]))
    if needed >= investable:
        reasons.append(RiskReason(code="NEAR_TERM_LIQUIDITY_CONFLICT", severity=Severity.blocking,
            message="未来十二个月用款不低于可投资金额。", field_paths=[f"cash_needed_within_12_months_{currency}", f"investable_amount_{currency}"],
            remediation=["减少投资金额", "延后投资计划"]))
    if acceptable_loss == 0 and a.accepts_individual_stocks:
        reasons.append(RiskReason(code="LOSS_AVERSION_EQUITY_CONFLICT", severity=Severity.blocking,
            message="不能接受亏损与投资个股相冲突。", field_paths=["max_acceptable_loss_pct", "accepts_individual_stocks"],
            remediation=["取消个股偏好", "重新确认可承受亏损"]))
    overlap = sorted(set(a.preferred_industries) & set(a.excluded_industries))
    if overlap:
        reasons.append(RiskReason(code="PREFERENCE_EXCLUSION_CONFLICT", severity=Severity.blocking,
            message=f"行业同时出现在偏好与禁投列表：{', '.join(overlap)}", field_paths=["preferred_industries", "excluded_industries"],
            remediation=["从偏好或禁投列表中移除冲突行业"]))
    if target >= 12 and horizon < 3:
        reasons.append(RiskReason(code="HORIZON_RETURN_CONFLICT", severity=Severity.needs_confirmation,
            message="短期限与较高目标回报存在冲突。", field_paths=["horizon_years", "target_return_pct"],
            remediation=["延长投资期限", "降低目标回报"]))

    final_score = min(willingness, capacity)
    if any(r.severity == Severity.needs_confirmation for r in reasons): final_score = min(final_score, 39)
    blocked = any(r.severity == Severity.blocking for r in reasons)
    if blocked: final_score = min(final_score, 19)
    return RiskAssessment(willingness=willingness, capacity=capacity, need=need,
        final_level=_band(final_score), blocked=blocked, reasons=reasons,
        household_income_per_member_usd=(round(a.value_for_risk("annual_income_usd") / a.household_members, 2)
            if a.household_members and a.value_for_risk("annual_income_usd") is not None else None))
