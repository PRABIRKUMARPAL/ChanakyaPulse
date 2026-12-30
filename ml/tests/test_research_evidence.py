import asyncio

import numpy as np
import pandas as pd

from agents.research_agents import EarningsAgent, FundamentalAgent
from services.research_evidence import ResearchEvidenceProvider
from services.research_pipeline import ResearchPipeline


class FakeTicker:
    quarterly_income_stmt = pd.DataFrame(
        [[1200, 1000], [120, 90]],
        index=["Total Revenue", "Net Income"],
        columns=[pd.Timestamp("2026-09-30"), pd.Timestamp("2026-06-30")],
    )
    quarterly_balance_sheet = pd.DataFrame(
        [[5000, 4800], [2200, 2100], [1800, 1700]],
        index=["Total Assets", "Total Debt", "Stockholders Equity"],
        columns=[pd.Timestamp("2026-09-30"), pd.Timestamp("2026-06-30")],
    )
    quarterly_cashflow = pd.DataFrame(
        [[150, 130]],
        index=["Operating Cash Flow"],
        columns=[pd.Timestamp("2026-09-30"), pd.Timestamp("2026-06-30")],
    )
    calendar = {"Earnings Date": [pd.Timestamp("2027-01-20")]}
    earnings_dates = pd.DataFrame(
        {"EPS Estimate": [2.4], "Reported EPS": [2.6]},
        index=[pd.Timestamp("2026-10-25")],
    )


class EmptyTicker:
    quarterly_income_stmt = pd.DataFrame()
    income_stmt = pd.DataFrame()
    quarterly_balance_sheet = pd.DataFrame()
    balance_sheet = pd.DataFrame()
    quarterly_cashflow = pd.DataFrame()
    cashflow = pd.DataFrame()
    calendar = {"Earnings Date": [pd.NaT]}
    earnings_dates = pd.DataFrame({"EPS Estimate": [np.nan]}, index=[pd.NaT])


class QuarterlyWithAnnualFallbackTicker:
    quarterly_income_stmt = pd.DataFrame(
        [[1200, 1000, 500]],
        index=["Total Revenue"],
        columns=[pd.Timestamp("2026-09-30"), pd.Timestamp("2026-06-30"), pd.NaT],
    )
    income_stmt = pd.DataFrame(
        [[900, 700], [90, 70]],
        index=["Total Revenue", "Net Income"],
        columns=[pd.Timestamp("2026-09-30"), pd.Timestamp("2025-12-31")],
    )
    quarterly_balance_sheet = pd.DataFrame()
    balance_sheet = pd.DataFrame()
    quarterly_cashflow = pd.DataFrame()
    cashflow = pd.DataFrame()
    calendar = None
    earnings_dates = pd.DataFrame()


class FailingTicker:
    @property
    def quarterly_income_stmt(self):
        raise RuntimeError("statement provider failed")

    income_stmt = pd.DataFrame()
    quarterly_balance_sheet = pd.DataFrame()
    balance_sheet = pd.DataFrame()
    quarterly_cashflow = pd.DataFrame()
    cashflow = pd.DataFrame()

    @property
    def calendar(self):
        raise RuntimeError("calendar provider failed")

    @property
    def earnings_dates(self):
        raise RuntimeError("results provider failed")


def test_provider_returns_structured_fundamental_and_earnings_provenance(monkeypatch):
    monkeypatch.setattr("services.research_evidence.yf.Ticker", lambda symbol: FakeTicker())

    result = asyncio.run(ResearchEvidenceProvider().fetch("TEST"))

    assert result["fundamentals"]["status"] == "available"
    assert result["fundamentals"]["fields"]["revenue"]["periods"][0] == {
        "period_end": "2026-09-30T00:00:00",
        "value": 1200.0,
        "frequency": "quarterly",
    }
    assert result["fundamentals"]["source"] == "Yahoo Finance via yfinance"
    assert result["fundamentals"]["retrieved_at"]
    assert result["earnings"]["status"] == "available"
    assert result["earnings"]["reported_results"][0]["Reported EPS"] == 2.6


def test_provider_falls_back_to_annual_fields_and_prefers_quarterly_periods(monkeypatch):
    monkeypatch.setattr(
        "services.research_evidence.yf.Ticker",
        lambda symbol: QuarterlyWithAnnualFallbackTicker(),
    )

    fundamentals = asyncio.run(ResearchEvidenceProvider().fetch("TEST"))["fundamentals"]
    revenue_periods = fundamentals["fields"]["revenue"]["periods"]
    net_income_periods = fundamentals["fields"]["net_income"]["periods"]

    assert fundamentals["status"] == "partial"
    assert [period["period_end"][:10] for period in revenue_periods] == [
        "2026-09-30", "2026-06-30", "2025-12-31",
    ]
    assert revenue_periods[0]["value"] == 1200
    assert revenue_periods[0]["frequency"] == "quarterly"
    assert revenue_periods[2]["value"] == 700
    assert revenue_periods[2]["frequency"] == "annual"
    assert [period["period_end"][:10] for period in net_income_periods] == [
        "2026-09-30", "2025-12-31",
    ]
    assert net_income_periods[0]["value"] == 90
    assert net_income_periods[0]["frequency"] == "annual"
    assert fundamentals["fields"]["total_assets"]["available"] is False


def test_provider_preserves_missing_fields_as_unavailable(monkeypatch):
    monkeypatch.setattr("services.research_evidence.yf.Ticker", lambda symbol: EmptyTicker())

    result = asyncio.run(ResearchEvidenceProvider().fetch("TEST"))

    assert result["fundamentals"]["status"] == "unavailable"
    assert result["fundamentals"]["available"] is False
    assert result["fundamentals"]["fields"]["revenue"] == {
        "available": False,
        "periods": [],
        "source": "Yahoo Finance via yfinance",
    }
    assert result["earnings"]["status"] == "unavailable"
    assert result["earnings"]["reported_results"] == []


def test_provider_errors_are_reported_without_fabricated_evidence(monkeypatch):
    monkeypatch.setattr("services.research_evidence.yf.Ticker", lambda symbol: FailingTicker())

    result = asyncio.run(ResearchEvidenceProvider().fetch("TEST"))

    assert result["fundamentals"]["status"] == "unavailable"
    assert any("statement provider failed" in error for error in result["fundamentals"]["errors"])
    assert result["earnings"]["status"] == "unavailable"
    assert any("calendar provider failed" in error for error in result["earnings"]["errors"])
    assert result["earnings"]["reported_results"] == []


def test_fundamental_and_earnings_agents_keep_structured_data_and_unavailable_states():
    fundamentals = {
        "status": "unavailable",
        "available": False,
        "source": "provider",
        "retrieved_at": "2026-12-30T00:00:00+00:00",
        "fields": {},
    }
    earnings = {
        "status": "partial",
        "available": True,
        "source": "provider",
        "retrieved_at": "2026-12-30T00:00:00+00:00",
        "calendar": {"Earnings Date": ["2027-01-20"]},
        "reported_results": [],
    }

    fundamental_agent = FundamentalAgent().run({"fundamental_evidence": fundamentals})
    earnings_agent = EarningsAgent().run({"earnings_evidence": earnings})

    assert fundamental_agent["status"] == "unavailable"
    assert fundamental_agent["structured_evidence"] == fundamentals
    assert fundamental_agent["provenance"]["source"] == "provider"
    assert earnings_agent["status"] == "partial"
    assert earnings_agent["structured_evidence"] == earnings
    assert earnings_agent["evidence"]


class FakeMLflow:
    def log_metric(self, key, value):
        pass

    def log_param(self, key, value):
        pass


def test_pipeline_preserves_provider_failure_and_existing_scoring(monkeypatch):
    end = pd.Timestamp.now(tz="UTC").normalize()
    history = pd.DataFrame(
        {"Close": np.linspace(100, 120, 140)},
        index=pd.date_range(end=end, periods=140, freq="B", tz="UTC"),
    )

    class Predictor:
        async def get_historical_data(self, symbol, period="2y"):
            return history

    class EvidenceFailure:
        async def fetch(self, symbol):
            raise RuntimeError("provider unavailable")

    pipeline = ResearchPipeline(Predictor(), None, FakeMLflow(), EvidenceFailure())
    pipeline._fetch_news = lambda symbol: asyncio.sleep(0, result=[])

    result = asyncio.run(pipeline.analyze("TEST"))

    assert result["fundamental_evidence"]["status"] == "unavailable"
    assert result["earnings_evidence"]["status"] == "unavailable"
    assert {item["factor"] for item in result["research_score"]["components"]} == {
        "trend", "momentum", "market_regime", "risk",
    }
