from datetime import date, timedelta

import pytest

from src.advisor.research import StockResearchService
from src.advisor.service import AdvisorProfileService
from tests.test_advisor_profile_risk import answers


def test_screen_and_snapshot_with_fixed_data(tmp_path):
    advisor = AdvisorProfileService(tmp_path / "advisor.db")
    profile = advisor.save_profile("owner", answers(preferred_industries=["technology"]))
    profile = advisor.assess("owner", profile.profile_id)
    assert not profile.assessment.blocked
    as_of = "2026-11-20"
    bars = [{"Date": (date(2025, 11, 17) + timedelta(days=i)).isoformat(),
             "Close": 100 + i / 10, "Volume": 1_000_000} for i in range(369)]
    statement = {"ok": True, "data": {"AAPL.US": {"periods": [
        {"FILED": "2026-01-30", "REPORT_DATE": "2025-12-31", "Revenues": 120,
         "NetIncomeLoss": 20, "NetCashProvidedByUsedInOperatingActivities": 25,
         "Assets": 200, "Liabilities": 50},
        {"FILED": "2025-01-30", "REPORT_DATE": "2024-12-31", "Revenues": 100}]}}}

    def fetch(name, params):
        if name == "get_stock_profile":
            symbol = params["ticker"]
            return {"ok": symbol == "AAPL.US", "data": {"listing": {
                "symbol": symbol.removesuffix(".US"), "quote_type": "EQUITY", "market_cap": 2_000_000_000},
                "sector": "Technology"}}
        if name == "get_market_data":
            return {"AAPL.US": bars, "_provenance": {"AAPL.US": {"volume_unit": "shares"}}}
        if name == "get_financial_statements":
            return statement
        raise AssertionError(name)

    service = StockResearchService(advisor, tmp_path / "research", fetch)
    result = service.screen_us_stocks("owner", profile.profile_id, 1, as_of=as_of)
    assert result["counts"]["recommended"] == 1
    assert result["recommendations"][0]["symbol"] == "AAPL.US"
    refs = {"profile": service.store_evidence("owner", "AAPL.US", fetch("get_stock_profile", {"ticker": "AAPL.US"})),
            "market": service.store_evidence("owner", "AAPL.US", fetch("get_market_data", {}))}
    snapshot = service.build_stock_research_snapshot("owner", "AAPL.US", profile.profile_id, 1,
                                                     refs, source_run_id=result["run_id"])
    assert snapshot["status"] == "partial"
    assert "income" in snapshot["missing_fields"]
    with pytest.raises(ValueError):
        service.build_stock_research_snapshot("owner", "MSFT.US", profile.profile_id, 1,
                                              refs, source_run_id=result["run_id"])


def test_dividend_objective_requires_cash_dividend_evidence(tmp_path):
    advisor = AdvisorProfileService(tmp_path / "advisor.db")
    profile = advisor.save_profile("owner", answers(objective="income"))
    profile = advisor.assess("owner", profile.profile_id)
    bars = [{"trade_date": "2026-11-20", "close": 100, "volume": 2_000_000}]

    def fetch(name, params):
        if name == "get_stock_profile":
            symbol = params["ticker"]
            return {"ok": True, "data": {"listing": {"symbol": symbol.removesuffix(".US"),
                    "quote_type": "EQUITY", "market_cap": 2_000_000_000},
                    "sector": "Technology", "sections": {"dividends": {"dividendRate": 2.0,
                    "dividendYield": 0.02}}}}
        if name == "get_market_data":
            return {"AAPL.US": bars, "_provenance": {"AAPL.US": {"volume_unit": "shares"}}}
        if name == "get_financial_statements":
            return {"ok": True, "data": {"AAPL.US": {"periods": [{"FILED": "2026-01-30",
                    "REPORT_DATE": "2025-12-31", "Revenues": 120, "NetIncomeLoss": 20,
                    "NetCashProvidedByUsedInOperatingActivities": 25,
                    "PaymentsToAcquirePropertyPlantAndEquipment": 5,
                    "Assets": 200, "Liabilities": 50}]}}}
        return {"ok": False}

    service = StockResearchService(advisor, tmp_path / "research", fetch)
    result = service.screen_us_stocks("owner", profile.profile_id, 1, as_of="2026-11-20")
    assert result["counts"]["recommended"] == 0
    assert result["filter_results"][0]["reasons"] == ["dividend_evidence_missing"]

    original_fetch = service.fetch
    def covered_fetch(name, params):
        result = original_fetch(name, params)
        if name == "get_financial_statements":
            result["data"]["AAPL.US"]["periods"][0]["PaymentsOfDividendsCommonStock"] = 10
        return result
    service.fetch = covered_fetch
    covered = service.screen_us_stocks("owner", profile.profile_id, 1, as_of="2026-11-20")
    assert covered["counts"]["recommended"] == 1
    assert covered["ranking"][0]["financial_metrics"]["dividend_fcf_coverage"] == 2
