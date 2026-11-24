"""Deterministic research runs over a versioned US equity universe."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Callable
from uuid import uuid4

from .personalization import map_research_preferences
from .service import AdvisorProfileService
from .models import ProfileRecord

CONFIG_VERSION = "us_research_v1"
MIN_MARKET_CAP_USD = 1_000_000_000
MIN_AVERAGE_VOLUME_SHARES = 1_000_000
SYMBOL = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}\.US$")
UNIVERSE_VERSION = "us_common_stock_v1"


def _json(raw):
    return json.loads(raw) if isinstance(raw, str) else raw


def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None


def _date(value):
    return str(value or "")[:10]


def _last_weekday():
    day = date.today() - timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day.isoformat()


def _evidence(field, value, unit, period, source, published_at, as_of):
    return dict(field=field, value=value, unit=unit, period=period,
                source=source, published_at=published_at, as_of=as_of)


def _bars(payload, symbol, as_of):
    panel = payload.get(symbol) or payload.get(symbol.removesuffix(".US")) or []
    if isinstance(panel, dict):
        panel = panel.get("rows") or panel.get("data") or []
    rows = []
    for row in panel:
        if not isinstance(row, dict):
            continue
        day = _date(row.get("trade_date") or row.get("date") or row.get("Date") or row.get("datetime") or row.get("timestamp"))
        close, volume = _number(row.get("close", row.get("Close"))), _number(row.get("volume", row.get("Volume")))
        if day and day <= as_of and close is not None and close > 0:
            rows.append((day, close, volume))
    return sorted(rows, key=lambda item: item[0])


def _price_metrics(rows):
    closes = [row[1] for row in rows]
    returns = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    volatility = (math.sqrt(sum((x - sum(returns) / len(returns)) ** 2 for x in returns) / (len(returns) - 1)) * math.sqrt(252)
                  if len(returns) > 1 else None)
    peak = closes[0]
    drawdown = 0.0
    for close in closes:
        peak = max(peak, close)
        drawdown = max(drawdown, 1 - close / peak)
    volume = [row[2] for row in rows[-20:] if row[2] is not None]
    return dict(volatility=volatility, max_drawdown=drawdown,
                return_252d=closes[-1] / closes[-253] - 1 if len(closes) >= 253 else None,
                avg_volume=sum(volume) / len(volume) if volume else None,
                last_close=closes[-1])


def _first(row, *fields):
    for field in fields:
        value = _number(row.get(field))
        if value is not None:
            return value
    return None


def _financial_metrics(statements):
    income = statements["income_annual"]
    cashflow = statements["cashflow_annual"]
    balance = statements["balance_annual"]
    latest = income[0]
    revenue = _first(latest, "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")
    prior_revenue = (_first(income[1], "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")
                     if len(income) > 1 else None)
    net = _first(latest, "NetIncomeLoss")
    operating_cash = _first(cashflow[0], "NetCashProvidedByUsedInOperatingActivities") if cashflow else None
    capex = _first(cashflow[0], "PaymentsToAcquirePropertyPlantAndEquipment") if cashflow else None
    dividends_paid = _first(cashflow[0], "PaymentsOfDividendsCommonStock", "PaymentsOfDividends") if cashflow else None
    free_cash_flow = operating_cash - capex if operating_cash is not None and capex is not None else None
    liabilities = _first(balance[0], "Liabilities") if balance else None
    assets = _first(balance[0], "Assets") if balance else None
    return dict(revenue_growth=(revenue / prior_revenue - 1 if revenue is not None and prior_revenue else None),
                net_margin=(net / revenue if net is not None and revenue else None),
                operating_cash_flow=operating_cash,
                capital_expenditure=capex, free_cash_flow=free_cash_flow,
                dividends_paid=dividends_paid,
                dividend_fcf_coverage=(free_cash_flow / dividends_paid if free_cash_flow is not None and dividends_paid and dividends_paid > 0 else None),
                debt_ratio=(liabilities / assets if liabilities is not None and assets else None))


class StockResearchService:
    """Injectable data source; artifacts contain the frozen profile and raw evidence."""

    def __init__(self, advisor: AdvisorProfileService, root: Path, fetch: Callable[[str, dict], str | dict]):
        self.advisor, self.root, self.fetch = advisor, root, fetch
        root.mkdir(parents=True, exist_ok=True)

    def _profile(self, owner, profile_id, version):
        profile = self.advisor.get_profile(owner, profile_id)
        if profile is None or profile.version != version:
            raise ValueError("profile version unavailable")
        return profile, map_research_preferences(profile)

    def _save(self, kind, payload):
        identifier = payload["run_id"] if kind == "runs" else payload["snapshot_id"]
        target = self.root / kind
        target.mkdir(parents=True, exist_ok=True)
        path = target / f"{identifier}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False), encoding="utf-8")
        return str(path)

    def _load_run(self, owner, run_id):
        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise ValueError("invalid run id")
        path = self.root / "runs" / f"{run_id}.json"
        run = json.loads(path.read_text(encoding="utf-8"))
        if run["owner_id"] != owner:
            raise PermissionError("run owner mismatch")
        return run

    def screen_us_stocks(self, owner, profile_id, profile_version, as_of=None,
                         universe_version=UNIVERSE_VERSION, max_candidates=10):
        profile, preferences = self._profile(owner, profile_id, profile_version)
        if universe_version != UNIVERSE_VERSION:
            raise ValueError("unknown universe version")
        if not isinstance(max_candidates, int) or not 1 <= max_candidates <= 10:
            raise ValueError("max_candidates must be 1..10")
        as_of = as_of or _last_weekday()
        date.fromisoformat(as_of)
        if as_of > date.today().isoformat():
            raise ValueError("future as_of")
        universe = json.loads((Path(__file__).parent / "us_common_stock_v1.json").read_text(encoding="utf-8"))
        run_id = uuid4().hex
        result = dict(run_id=run_id, owner_id=owner, profile_id=profile_id,
                      profile_version=profile_version, profile_snapshot=profile.model_dump(mode="json"),
                      preferences=asdict(preferences), as_of=as_of, universe_version=universe_version,
                      config_version=CONFIG_VERSION, universe=universe, filter_results=[], ranking=[],
                      recommendations=[], warnings=[])
        candidates = []
        for item in universe[:100]:
            symbol = item["symbol"]
            record = dict(symbol=symbol, stage="identity", passed=False, reasons=[], evidence=[])
            result["filter_results"].append(record)
            try:
                raw = _json(self.fetch("get_stock_profile", {"ticker": symbol, "sections": ["key_stats", "financials", "dividends"]}))
                listing = raw.get("data", {}).get("listing", {})
                if not raw.get("ok") or listing.get("quote_type") != "EQUITY" or listing.get("symbol", "").upper() != symbol.removesuffix(".US") or listing.get("currency") not in (None, "USD"):
                    record["reasons"].append("identity_invalid")
                    continue
                market_cap = _number(listing.get("market_cap"))
                if market_cap is None or market_cap < MIN_MARKET_CAP_USD:
                    record["reasons"].append("market_cap_missing_or_below_minimum")
                    continue
                sector = raw.get("data", {}).get("sector")
                sector = {"Technology": "technology", "Healthcare": "healthcare",
                          "Financial Services": "financials", "Consumer Cyclical": "consumer_discretionary",
                          "Consumer Defensive": "consumer_staples", "Industrials": "industrials",
                          "Energy": "energy", "Utilities": "utilities", "Basic Materials": "materials",
                          "Real Estate": "real_estate", "Communication Services": "communication_services"}.get(sector)
                if sector is None:
                    result["warnings"].append(f"{symbol}: unmapped sector")
                if sector in preferences.excluded_sectors:
                    record["reasons"].append("excluded_sector")
                    continue
                record["stage"] = "market"
                start = (date.fromisoformat(as_of) - timedelta(days=420)).isoformat()
                market = _json(self.fetch("get_market_data", dict(codes=[symbol], start_date=start,
                             end_date=as_of, source="auto", interval="1D", max_rows=0)))
                rows = _bars(market, symbol, as_of)
                if not rows or rows[-1][0] < (date.fromisoformat(as_of) - timedelta(days=7)).isoformat():
                    record["reasons"].append("market_missing_or_stale")
                    continue
                metrics = _price_metrics(rows)
                volume_unit = (market.get("_provenance", {}).get(symbol) or {}).get("volume_unit")
                if volume_unit != "shares" or metrics["avg_volume"] is None or metrics["avg_volume"] < MIN_AVERAGE_VOLUME_SHARES:
                    record["reasons"].append("volume_missing_or_below_minimum")
                    continue
                max_loss = profile.answers.max_acceptable_loss_pct
                if max_loss is not None and metrics["max_drawdown"] > max_loss / 100:
                    record["reasons"].append("user_drawdown_limit")
                    continue
                record["evidence"].append(_evidence("last_close", metrics["last_close"], "USD", rows[-1][0],
                                                    "get_market_data", rows[-1][0], as_of))
                score = 50 + 25 * (metrics["return_252d"] or 0) - 25 * (metrics["volatility"] or 0) - 20 * metrics["max_drawdown"]
                candidates.append((score, symbol, record, metrics, raw, market, sector))
                record["passed"] = True
            except Exception as exc:
                record["reasons"].append("source_error")
                record["error"] = str(exc)[:200]
        candidates.sort(key=lambda row: (-row[0], row[1]))
        for _, symbol, record, metrics, profile_raw, market_raw, sector in candidates[15:]:
            record.update(stage="market_preselection", passed=False, reasons=["outside_top_15"])
        scored = []
        for pre_score, symbol, record, metrics, profile_raw, market_raw, sector in candidates[:15]:
            record["stage"] = "financials"
            statements = {}
            try:
                for statement in ("income", "balance", "cashflow"):
                    for period in ("annual", "quarter"):
                        data = _json(self.fetch("get_financial_statements", dict(code=symbol, statement=statement, period=period)))
                        if not data.get("ok"):
                            raise ValueError(f"{statement}_{period}_unavailable")
                        periods = data.get("data", {}).get(symbol, {}).get("periods", [])
                        eligible = [p for p in periods if _date(p.get("FILED") or p.get("filed") or p.get("published_at"))
                                    and _date(p.get("LAST_FILED") or p.get("FILED") or p.get("filed") or p.get("published_at")) <= as_of]
                        statements[f"{statement}_{period}"] = eligible
                if not statements["income_annual"] or not statements["cashflow_annual"]:
                    record["reasons"].append("required_financials_missing")
                    record["passed"] = False
                    continue
                financial = _financial_metrics(statements)
                if financial["operating_cash_flow"] is None or financial["net_margin"] is None:
                    record["reasons"].append("required_financial_fields_missing")
                    record["passed"] = False
                    continue
                if "dividend" in preferences.objectives:
                    dividend = raw.get("data", {}).get("sections", {}).get("dividends", {})
                    if (_number(dividend.get("dividendRate")) is None or
                            _number(dividend.get("dividendYield")) is None or
                            financial["dividend_fcf_coverage"] is None):
                        record["reasons"].append("dividend_evidence_missing")
                        record["passed"] = False
                        continue
                    if financial["dividend_fcf_coverage"] < 1:
                        record["reasons"].append("dividend_not_covered_by_fcf")
                        record["passed"] = False
                        continue
                match = 70 if sector in preferences.preferred_sectors else 50
                market_score = max(0, min(100, pre_score))
                fundamental = max(0, min(100, 50 + 100 * financial["net_margin"] +
                                  (50 * financial["revenue_growth"] if financial["revenue_growth"] is not None else 0) +
                                  (10 if financial["operating_cash_flow"] > 0 else -20)))
                risk = max(0, min(100, 100 - 100 * (metrics["volatility"] or 0) - 100 * metrics["max_drawdown"]))
                total = .30 * match + .25 * market_score + .30 * fundamental + .15 * risk
                scored.append(dict(symbol=symbol, total_score=round(total, 4), scores=dict(match=match, market=market_score,
                              fundamental=fundamental, risk=risk), coverage=1.0, evidence=record["evidence"],
                              market_date=record["evidence"][0]["period"], financial_metrics=financial,
                              financials=statements))
                record["passed"] = True
            except Exception as exc:
                record.update(passed=False, reasons=["financial_source_error"], error=str(exc)[:200])
        scored.sort(key=lambda row: (-row["total_score"], -row["coverage"], row["symbol"]))
        result["ranking"] = [dict(rank=i + 1, **row) for i, row in enumerate(scored)]
        result["recommendations"] = [dict(rank=row["rank"], symbol=row["symbol"], score=row["total_score"])
                                     for row in result["ranking"][:max_candidates]]
        result["counts"] = dict(universe=len(universe), market_eligible=len(candidates),
                                financial_checked=min(len(candidates), 15), eligible=len(scored),
                                recommended=len(result["recommendations"]))
        result["status"] = "partial" if any(r.get("error") for r in result["filter_results"]) else "complete"
        result["artifact_ref"] = self._save("runs", result)
        return {key: value for key, value in result.items() if key not in ("owner_id", "profile_snapshot")}

    def build_stock_research_snapshot(self, owner, symbol, profile_id, profile_version,
                                      evidence_refs=None, source_run_id=None, as_of=None):
        if not SYMBOL.fullmatch(symbol):
            raise ValueError("canonical US symbol required")
        run = self._load_run(owner, source_run_id) if source_run_id else None
        if run and (run["profile_id"] != profile_id or run["profile_version"] != profile_version or
                    symbol not in {r["symbol"] for r in run["recommendations"]}):
            raise ValueError("source run/profile/symbol mismatch")
        if run:
            profile = ProfileRecord.model_validate(run["profile_snapshot"])
            preferences = map_research_preferences(profile)
        else:
            profile, preferences = self._profile(owner, profile_id, profile_version)
        as_of = as_of or (run["as_of"] if run else _last_weekday())
        date.fromisoformat(as_of)
        if evidence_refs is None:
            evidence_refs = {}
        if not isinstance(evidence_refs, dict):
            raise ValueError("evidence_refs must be server artifact references")
        evidence = {}
        for name, ref in evidence_refs.items():
            if not isinstance(ref, str) or not re.fullmatch(r"[a-f0-9]{32}", ref):
                raise ValueError("invalid evidence reference")
            path = self.root / "evidence" / f"{ref}.json"
            item = json.loads(path.read_text(encoding="utf-8"))
            if item["owner_id"] != owner or item["symbol"] != symbol:
                raise PermissionError("evidence owner or symbol mismatch")
            evidence[name] = item["payload"]
        if not evidence_refs:
            start = (date.fromisoformat(as_of) - timedelta(days=420)).isoformat()
            requests = {
                "profile": ("get_stock_profile", {"ticker": symbol, "sections": ["key_stats", "financials", "dividends"]}),
                "market": ("get_market_data", {"codes": [symbol], "start_date": start,
                                              "end_date": as_of, "interval": "1D", "max_rows": 0}),
                "income": ("get_financial_statements", {"code": symbol, "statement": "income", "period": "annual"}),
                "balance": ("get_financial_statements", {"code": symbol, "statement": "balance", "period": "annual"}),
                "cashflow": ("get_financial_statements", {"code": symbol, "statement": "cashflow", "period": "annual"}),
                "sec": ("get_sec_filings", {"ticker": symbol}),
                "news": ("get_stock_news", {"ticker": symbol}),
            }
            for name, (tool, params) in requests.items():
                try:
                    payload = _json(self.fetch(tool, params))
                    if isinstance(payload, dict) and payload.get("ok") is False:
                        continue
                    evidence[name] = payload
                    evidence_refs[name] = self.store_evidence(owner, symbol, payload)
                except Exception:
                    continue
        identity = evidence.get("profile", {}).get("data", {}).get("listing", {})
        bars = _bars(evidence.get("market", {}), symbol, as_of)
        missing = []
        if identity.get("quote_type") != "EQUITY" or identity.get("symbol", "").upper() != symbol.removesuffix(".US"):
            missing.append("confirmed_identity")
        if not bars:
            missing.append("market_data")
        metrics = _price_metrics(bars) if bars else {}
        for name in ("income", "balance", "cashflow", "sec", "news"):
            if name not in evidence:
                missing.append(name)
        dividend_metrics = {}
        if "dividend" in preferences.objectives:
            declared = evidence.get("profile", {}).get("data", {}).get("sections", {}).get("dividends", {})
            periods = evidence.get("cashflow", {}).get("data", {}).get(symbol, {}).get("periods", [])
            row = periods[0] if periods else {}
            operating = _first(row, "NetCashProvidedByUsedInOperatingActivities")
            capex = _first(row, "PaymentsToAcquirePropertyPlantAndEquipment")
            paid = _first(row, "PaymentsOfDividendsCommonStock", "PaymentsOfDividends")
            fcf = operating - capex if operating is not None and capex is not None else None
            dividend_metrics = dict(dividend_rate=_number(declared.get("dividendRate")),
                                    dividend_yield=_number(declared.get("dividendYield")),
                                    dividends_paid=paid, free_cash_flow=fcf,
                                    fcf_coverage=(fcf / paid if fcf is not None and paid and paid > 0 else None),
                                    cashflow_period=row.get("REPORT_DATE"))
            if any(dividend_metrics[k] is None for k in ("dividend_rate", "dividend_yield", "dividends_paid", "fcf_coverage")):
                missing.append("dividend_evidence")
        snapshot = dict(snapshot_id=uuid4().hex, owner_id=owner, symbol=symbol, profile_id=profile_id,
                        profile_version=profile_version, profile_snapshot=profile.model_dump(mode="json"),
                        preferences=asdict(preferences), source_run_id=source_run_id, as_of=as_of,
                        metrics=metrics, dividend_metrics=dividend_metrics, evidence_refs=evidence_refs, missing_fields=missing,
                        data_warnings=[], coverage=max(0, (6 - len(missing)) / 6),
                        confidence="low" if missing else "high",
                        status="failed" if "confirmed_identity" in missing or "market_data" in missing else "partial" if missing else "complete")
        snapshot["artifact_ref"] = self._save("snapshots", snapshot)
        return {key: value for key, value in snapshot.items() if key not in ("owner_id", "profile_snapshot")}

    def store_evidence(self, owner, symbol, payload):
        """Store a server fetched result and return a reference, never raw agent numbers."""
        if not SYMBOL.fullmatch(symbol):
            raise ValueError("canonical US symbol required")
        ref = uuid4().hex
        path = self.root / "evidence"
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{ref}.json").write_text(json.dumps(dict(owner_id=owner, symbol=symbol, payload=_json(payload))), encoding="utf-8")
        return ref
