from __future__ import annotations

from .models import QuestionnaireDefinition


QUESTIONNAIRE = QuestionnaireDefinition.model_validate({
    "schema_version": "advisor_profile_v1",
    "steps": [
        {"id": "basics", "title": "基本情况", "description": "用于判断投资期限和承受能力。", "fields": [
            {"name": "age_band", "type": "select", "label": "年龄范围", "options": [{"value": v, "label": v} for v in ["18-29", "30-44", "45-59", "60+"]]},
            {"name": "investment_experience_years", "type": "number", "label": "投资经验（年）", "min": 0, "max": 80},
        ]},
        {"id": "income", "title": "收入", "description": "仅用于风险能力计算。", "fields": [
            {"name": "annual_income_hkd", "type": "number", "label": "年收入（港元）", "min": 1},
        ]},
        {"id": "liquidity", "title": "流动性保障", "description": "投资前应保留应急资金。", "fields": [
            {"name": "emergency_fund_months", "type": "number", "label": "应急资金可覆盖月数", "min": 0, "max": 120},
            {"name": "cash_needed_within_12_months_hkd", "type": "number", "label": "未来12个月需用资金（港元）", "min": 0},
        ]},
        {"id": "amount", "title": "投资金额", "description": "用于判断组合与整手可执行性。", "fields": [
            {"name": "investable_amount_hkd", "type": "number", "label": "可投资金额（港元）", "min": 1},
        ]},
        {"id": "horizon", "title": "投资期限", "description": "期限越短，权益类风险能力越低。", "fields": [
            {"name": "horizon_years", "type": "number", "label": "计划持有年数", "min": 0.1, "max": 100},
        ]},
        {"id": "loss", "title": "亏损承受", "description": "请选择真实可承受范围。", "fields": [
            {"name": "max_acceptable_loss_pct", "type": "number", "label": "最大可接受亏损（%）", "min": 0, "max": 100},
            {"name": "market_drop_reaction", "type": "select", "label": "市场下跌20%时", "options": [{"value": "sell_all", "label": "全部卖出"}, {"value": "reduce", "label": "减少持仓"}, {"value": "hold", "label": "继续持有"}, {"value": "buy_more", "label": "追加投资"}]},
        ]},
        {"id": "goal", "title": "目标", "description": "目标回报不会提高你的风险能力上限。", "fields": [
            {"name": "objective", "type": "select", "label": "主要目标", "options": [{"value": "capital_preservation", "label": "保本优先"}, {"value": "income", "label": "稳定收入"}, {"value": "balanced_growth", "label": "平衡增长"}, {"value": "long_term_growth", "label": "长期增长"}]},
            {"name": "target_return_pct", "type": "number", "label": "期望年回报（%）", "required": False, "min": 0, "max": 100},
        ]},
        {"id": "assets", "title": "产品偏好", "description": "新手通常优先使用宽基ETF。", "fields": [
            {"name": "accepts_etf", "type": "boolean", "label": "接受ETF"},
            {"name": "accepts_individual_stocks", "type": "boolean", "label": "接受个股"},
        ]},
        {"id": "preferences", "title": "行业偏好", "description": "偏好不能覆盖风险和禁投约束。", "fields": [
            {"name": "preferred_industries", "type": "tags", "label": "偏好行业", "required": False},
            {"name": "excluded_industries", "type": "tags", "label": "禁投行业", "required": False},
            {"name": "notes", "type": "text", "label": "其他说明", "required": False},
        ]},
    ],
})
