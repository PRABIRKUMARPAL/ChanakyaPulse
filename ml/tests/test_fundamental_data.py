import asyncio
from unittest.mock import patch

from services.fundamental_data import FundamentalDataService
from agents.research_agents import FundamentalAgent


def test_fundamental_service_normalizes_supported_numeric_metrics():
    info = {
        "marketCap": 1_000_000, "trailingPE": 18.5, "forwardPE": 16.2,
        "returnOnEquity": 0.21, "profitMargins": 0.12, "operatingMargins": 0.16,
        "revenueGrowth": 0.08, "earningsGrowth": None, "debtToEquity": "not-reported",
    }
    with patch("services.fundamental_data.yf.Ticker") as ticker:
        ticker.return_value.info = info
        result = asyncio.run(FundamentalDataService().fetch("RELIANCE.NS"))
    assert result["symbol"] == "RELIANCE.NS"
    assert result["available"] is True
    assert result["status"] == "available"
    assert result["metrics"]["market_cap"] == 1_000_000
    assert result["metrics"]["return_on_equity"] == 0.21
    assert "earnings_growth" in result["missing_metrics"]
    assert "debt_to_equity" in result["missing_metrics"]


def test_fundamental_service_reports_empty_provider_data_without_guessing():
    with patch("services.fundamental_data.yf.Ticker") as ticker:
        ticker.return_value.info = {}
        result = asyncio.run(FundamentalDataService().fetch("UNKNOWN"))
    assert result["available"] is False
    assert result["status"] == "unavailable"
    assert result["metrics"] == {}
    assert result["coverage"] == 0.0
    assert result["reason"] == "provider_returned_no_supported_fundamental_metrics"


def test_fundamental_service_returns_unavailable_on_provider_exception():
    with patch("services.fundamental_data.yf.Ticker", side_effect=RuntimeError("provider down")):
        result = asyncio.run(FundamentalDataService().fetch("RELIANCE.NS"))
    assert result["available"] is False
    assert result["reason"] == "provider_request_failed"


def test_fundamental_agent_uses_only_returned_metrics():
    result = FundamentalAgent().run({
        "fundamentals": {
            "available": True, "source": "Yahoo Finance",
            "metrics": {"trailing_pe": 18.5, "return_on_equity": 0.21},
            "missing_metrics": ["market_cap"],
        }
    })
    assert result["status"] == "partial"
    assert any("Trailing P/E: 18.50" in item for item in result["evidence"])
    assert any("Return on equity: 21.00%" in item for item in result["evidence"])
    assert any("market_cap" in item for item in result["evidence"])
