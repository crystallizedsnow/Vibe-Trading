import json
from unittest.mock import patch

import pandas as pd
import pytest

from src.tools.equity_risk_summary_tool import EquityRiskSummaryTool


def test_returns_objective_risk_metrics_without_recommendation():
    frame = pd.DataFrame({
        "date": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
        "close": [100.0, 110.0, 88.0, 99.0],
        "volume": [1000.0, 1200.0, 800.0, 1000.0],
    })
    with patch(
        "src.tools.equity_risk_summary_tool.fetch_market_data",
        return_value={"00700.HK": frame, "_provenance": {"00700.HK": {"source": "test"}}, "_unresolved": []},
    ):
        payload = json.loads(EquityRiskSummaryTool().execute(
            codes=["00700.HK"], start_date="2026-01-01", end_date="2026-01-04"
        ))

    metrics = payload["data"]["metrics"]["00700.HK"]
    assert payload["ok"] is True
    assert metrics["total_return_pct"] == pytest.approx(-1.0)
    assert metrics["max_drawdown_pct"] == pytest.approx(-20.0)
    assert metrics["annualized_volatility_pct"] is not None
    assert metrics["turnover_amount_cv"] is not None
    assert "recommendation" not in payload["data"]


def test_rejects_invalid_date_range():
    payload = json.loads(EquityRiskSummaryTool().execute(
        codes=["00700.HK"], start_date="2026-02-01", end_date="2026-01-01"
    ))
    assert payload["ok"] is False
