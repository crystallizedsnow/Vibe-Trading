"""Objective price-risk summaries for equity research; no recommendation logic."""

from __future__ import annotations

import json
import math
from typing import Any

import pandas as pd

from src.agent.tools import BaseTool
from src.market_data import fetch_market_data
from src.tools.market_data_tool import _valid_iso_date
from src.tools.technical_indicator_tool import _extract_close_series, _extract_volume_series


def _error(message: str) -> str:
    return json.dumps({"ok": False, "error": message}, ensure_ascii=False)


def _number(value: float | int | None) -> float | None:
    return None if value is None or not math.isfinite(float(value)) else float(value)


def _metrics(payload: Any) -> dict[str, float | int | None] | None:
    close = _extract_close_series(payload)
    if close is None:
        return None
    close = close.dropna().astype(float)
    if len(close) < 2:
        return None
    returns = close.pct_change().dropna()
    running_high = close.cummax()
    drawdowns = close.div(running_high).sub(1.0)
    volume = _extract_volume_series(payload)
    amount_cv = None
    if volume is not None:
        volume = volume.reindex(close.index).astype(float)
        amounts = close.mul(volume).dropna()
        if len(amounts) >= 2 and float(amounts.mean()) != 0:
            amount_cv = float(amounts.std(ddof=1) / amounts.mean())
    periods_per_year = 252
    annualized_volatility = (
        float(returns.std(ddof=1) * math.sqrt(periods_per_year))
        if len(returns) >= 2 else None
    )
    annualized_return = (
        float((close.iloc[-1] / close.iloc[0]) ** (periods_per_year / len(returns)) - 1)
        if len(returns) else None
    )
    return {
        "bars": int(len(close)),
        "total_return_pct": _number((close.iloc[-1] / close.iloc[0] - 1) * 100),
        "annualized_return_pct": _number(annualized_return * 100 if annualized_return is not None else None),
        "annualized_volatility_pct": _number(annualized_volatility * 100 if annualized_volatility is not None else None),
        "max_drawdown_pct": _number(float(drawdowns.min() * 100)),
        "worst_daily_return_pct": _number(float(returns.min() * 100)) if len(returns) else None,
        "turnover_amount_cv": _number(amount_cv),
    }


class EquityRiskSummaryTool(BaseTool):
    """Calculate objective return, drawdown, volatility, and liquidity metrics."""

    name = "summarize_equity_risk"
    description = (
        "Fetch daily OHLCV through the shared market-data loader and calculate objective "
        "per-stock return, annualized volatility, maximum drawdown, worst daily return, "
        "and turnover-amount stability. It does not rank, score, or recommend stocks; "
        "use its evidence with an investor profile for an LLM investment-value judgment."
    )
    parameters = {
        "type": "object",
        "properties": {
            "codes": {"type": "array", "items": {"type": "string"}, "description": "Canonical stock symbols, e.g. [\"00700.HK\"]."},
            "start_date": {"type": "string", "description": "Inclusive YYYY-MM-DD start date."},
            "end_date": {"type": "string", "description": "Inclusive YYYY-MM-DD end date."},
            "source": {"type": "string", "description": "Optional shared-loader source; defaults to auto.", "default": "auto"},
        },
        "required": ["codes", "start_date", "end_date"],
    }
    repeatable = True
    is_readonly = True

    def execute(self, **kwargs: Any) -> str:
        codes = kwargs.get("codes")
        if not isinstance(codes, list) or not codes or any(not isinstance(code, str) or not code.strip() for code in codes):
            return _error("codes must be a non-empty list of symbols")
        start_date, end_date = kwargs.get("start_date"), kwargs.get("end_date")
        if not isinstance(start_date, str) or not isinstance(end_date, str) or not _valid_iso_date(start_date) or not _valid_iso_date(end_date) or start_date > end_date:
            return _error("start_date and end_date must be valid YYYY-MM-DD dates with start_date <= end_date")
        source = kwargs.get("source", "auto")
        try:
            payload = fetch_market_data(
                codes=[code.strip() for code in codes], start_date=start_date, end_date=end_date,
                source=source, interval="1D", max_rows=0, include_provenance=True,
            )
        except Exception as exc:  # noqa: BLE001
            return _error(f"market-data request failed: {exc}")
        results: dict[str, Any] = {}
        for code in codes:
            symbol = code.strip()
            metrics = _metrics(payload.get(symbol))
            results[symbol] = metrics if metrics is not None else {"error": "insufficient usable daily OHLCV"}
        return json.dumps({
            "ok": True, "source": "market_data", "data": {
                "start_date": start_date, "end_date": end_date, "metrics": results,
                "provenance": payload.get("_provenance", {}),
                "unresolved": payload.get("_unresolved", []),
            },
        }, ensure_ascii=False)
