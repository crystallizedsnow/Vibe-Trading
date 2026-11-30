from __future__ import annotations

from .models import QuestionnaireDefinition
from .ranges import options


QUESTIONNAIRE = QuestionnaireDefinition.model_validate({
    "schema_version": "advisor_profile_v3_hk",
    "steps": [
        {"id": "basics", "title": "基本情况", "description": "用于判断投资期限和承受能力。", "fields": [
            {"name": "age_band", "type": "select", "label": "年龄范围", "options": [{"value": v, "label": v} for v in ["18-29", "30-44", "45-59", "60+"]]},
            {"name": "investment_experience_years", "type": "select", "label": "投资经验（年）", "options": options("investment_experience_years")},
        ]},
        {"id": "income", "title": "家庭收入", "description": "选择家庭成员合计年收入与家庭总人数；系统按收入档位代表值估算人均年收入。", "fields": [
            {"name": "annual_income_hkd", "type": "select", "label": "家庭合计年收入（港币）", "options": options("annual_income_hkd")},
            {"name": "household_members", "type": "number", "label": "家庭成员人数（含本人）", "min": 1, "max": 30},
        ]},
        {"id": "liquidity", "title": "流动性保障", "description": "投资前应保留应急资金。", "fields": [
            {"name": "emergency_fund_months", "type": "select", "label": "应急资金可覆盖月数", "options": options("emergency_fund_months")},
            {"name": "cash_needed_within_12_months_hkd", "type": "select", "label": "未来12个月需用资金（港币）", "options": options("cash_needed_within_12_months_hkd")},
        ]},
        {"id": "amount", "title": "投资金额", "description": "请按港币填写；用于判断资金承受能力。", "fields": [
            {"name": "investable_amount_hkd", "type": "select", "label": "可投资金额（港币）", "options": options("investable_amount_hkd")},
        ]},
        {"id": "horizon", "title": "投资期限", "description": "期限越短，权益类风险能力越低。", "fields": [
            {"name": "horizon_years", "type": "select", "label": "计划持有年数", "options": options("horizon_years")},
        ]},
        {"id": "loss", "title": "亏损承受", "description": "请选择真实可承受范围。", "fields": [
            {"name": "max_acceptable_loss_pct", "type": "select", "label": "最大可接受亏损（%）", "options": options("max_acceptable_loss_pct")},
            {"name": "market_drop_reaction", "type": "select", "label": "市场下跌20%时", "options": [{"value": "sell_all", "label": "全部卖出"}, {"value": "reduce", "label": "减少持仓"}, {"value": "hold", "label": "继续持有"}, {"value": "buy_more", "label": "追加投资"}]},
        ]},
        {"id": "goal", "title": "目标", "description": "目标回报不会提高你的风险能力上限。", "fields": [
            {"name": "objective", "type": "select", "label": "主要目标", "options": [{"value": "capital_preservation", "label": "保本优先"}, {"value": "income", "label": "稳定收入"}, {"value": "balanced_growth", "label": "平衡增长"}, {"value": "long_term_growth", "label": "长期增长"}]},
            {"name": "target_return_pct", "type": "select", "label": "期望年回报（%）", "required": False, "options": options("target_return_pct")},
        ]},
        {"id": "preferences", "title": "行业偏好", "description": "偏好不能覆盖风险和禁投约束。", "fields": [
            {"name": "preferred_industries", "type": "multiselect", "label": "偏好投资领域", "options": [{"value": value, "label": label} for value, label in [("technology", "科技"), ("healthcare", "医疗保健"), ("financials", "金融"), ("consumer_discretionary", "可选消费"), ("consumer_staples", "必需消费"), ("industrials", "工业"), ("energy", "能源"), ("utilities", "公用事业"), ("materials", "原材料"), ("real_estate", "房地产"), ("communication_services", "通信服务")]]},
            {"name": "excluded_industries", "type": "multiselect", "label": "禁投领域", "required": False, "options": [{"value": value, "label": label} for value, label in [("technology", "科技"), ("healthcare", "医疗保健"), ("financials", "金融"), ("consumer_discretionary", "可选消费"), ("consumer_staples", "必需消费"), ("industrials", "工业"), ("energy", "能源"), ("utilities", "公用事业"), ("materials", "原材料"), ("real_estate", "房地产"), ("communication_services", "通信服务")]]},
            {"name": "excluded_symbols", "type": "text", "label": "禁投股票代码（逗号分隔）", "required": False},
            {"name": "notes", "type": "text", "label": "其他说明", "required": False},
        ]},
    ],
})
