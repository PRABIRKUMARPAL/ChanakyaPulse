import asyncio
from datetime import datetime

import pandas as pd
import pytest
from fastapi import HTTPException

from backend.routers import stocks
from backend.services import stock_service
from backend.services.market_data.yahoo_finance_provider import YahooFinanceProvider


class FakeTicker:
    def __init__(self, symbol, history_error=None):
        self.symbol = symbol
        self.history_error = history_error
        self.history_timeout = None

    def history(self, *, period, timeout):
        self.history_timeout = timeout
        if self.history_error:
            raise self.history_error
        return pd.DataFrame(
            [{"Open": 10.126, "High": 12.126, "Low": 9.126, "Close": 11.126, "Volume": 20}],
            index=[pd.Timestamp("2026-01-02")],
        )

    def get_info(self):
        return {
            "longName": "Example Corp",
            "previousClose": 10,
            "volume": 20,
            "marketCap": 500,
            "currency": "USD",
        }


class FakeMarketData:
    def get_quote(self, symbol):
        if symbol == "FAIL":
            raise RuntimeError("provider unavailable")
        return {
            "symbol": symbol.upper(),
            "name": "Example Corp",
            "current_price": 11.13,
            "previous_close": 10.0,
            "change": 1.13,
            "change_percent": 11.3,
            "volume": 20,
            "market_cap": 500,
            "pe_ratio": 12,
            "currency": "USD",
            "sector": "Technology",
            "industry": "Software",
            "day_high": 12,
            "day_low": 9,
            "fifty_two_week_high": 15,
            "fifty_two_week_low": 5,
            "timestamp": datetime.now().isoformat(),
        }

    def get_history(self, symbol, period):
        if symbol == "FAIL":
            raise RuntimeError("history provider unavailable")
        return [{
            "date": "2026-01-02",
            "open": 10.13,
            "high": 12.13,
            "low": 9.13,
            "close": 11.13,
            "volume": 20,
        }]

    def search(self, query):
        if query == "FAIL":
            raise RuntimeError("search provider unavailable")
        return [{
            "symbol": "EXM",
            "name": "Example Corp",
            "exchange": "NYSE",
            "sector": "Technology",
            "industry": "Software",
        }]


@pytest.fixture
def fake_market_data(monkeypatch):
    monkeypatch.setattr(stock_service, "market_data_provider", FakeMarketData())
    return stock_service.market_data_provider


def test_search_route_keeps_response_contract(fake_market_data):
    response = asyncio.run(stocks.search_stocks("example"))
    assert response["results"] == [{
        "symbol": "EXM",
        "name": "Example Corp",
        "exchange": "NYSE",
        "sector": "Technology",
        "industry": "Software",
        "match_type": "yahoo_search",
    }]
    assert response["count"] == 1


def test_search_provider_failure_remains_502(fake_market_data):
    with pytest.raises(HTTPException) as captured:
        asyncio.run(stocks.search_stocks("FAIL"))
    assert captured.value.status_code == 502
    assert "search provider unavailable" in captured.value.detail


def test_quote_route_keeps_response_contract(fake_market_data):
    response = asyncio.run(stocks.get_stock_quote("exm"))
    assert response["symbol"] == "EXM"
    assert response["current_price"] == 11.13
    assert set(response) == {
        "symbol", "name", "current_price", "change", "change_percent",
        "volume", "timestamp",
    }


def test_batch_quote_keeps_success_and_failure_shapes(fake_market_data):
    body = stocks.get_multiple_stocks("exm,fail")
    assert body["requested_symbols"] == ["EXM", "FAIL"]
    assert body["successful_count"] == 1
    assert body["error_count"] == 1
    assert body["stocks"][0]["current_price"] == 11.13
    assert body["errors"][0]["symbol"] == "FAIL"
    assert body["errors"][0]["details"] == "provider unavailable"


def test_history_route_keeps_normalized_response_contract(fake_market_data):
    response = asyncio.run(stocks.get_stock_history("exm", "5d"))
    assert response["period"] == "5d"
    assert response["data_points"] == 1
    assert response["data"][0]["close"] == 11.13


def test_router_service_compatibility_methods_are_preserved(fake_market_data):
    assert stocks.StockService.get_stock_data("exm")["current_price"] == 11.13
    assert stocks.StockService.get_stock_history("exm")["data_points"] == 1
    assert stocks.StockService.search_stocks("example")[0]["match_type"] == "yahoo_search"


def test_provider_normalizes_data_and_forwards_timeout():
    ticker = FakeTicker("exm")
    provider = YahooFinanceProvider(timeout=3.5, ticker_factory=lambda _: ticker)
    quote = provider.get_quote("exm")
    history = provider.get_history("exm", "5d")

    assert quote["symbol"] == "EXM"
    assert quote["current_price"] == 11.126
    assert history[0]["close"] == 11.13
    assert ticker.history_timeout == 3.5


def test_provider_search_normalizes_equities_and_applies_timeout():
    class FakeSearchResult:
        quotes = [
            {
                "quoteType": "EQUITY",
                "symbol": "exm",
                "longname": "Example Corp",
                "exchange": "NYSE",
            },
            {"quoteType": "ETF", "symbol": "FUND", "longname": "Example Fund"},
            {"quoteType": "EQUITY", "symbol": "MISSING"},
        ]

    calls = []

    def search_factory(query, **kwargs):
        calls.append((query, kwargs))
        return FakeSearchResult()

    provider = YahooFinanceProvider(timeout=4, search_factory=search_factory)
    assert provider.search(" example ") == [{
        "symbol": "EXM",
        "name": "Example Corp",
        "exchange": "NYSE",
        "sector": "",
        "industry": "",
    }]
    assert calls == [("example", {"max_results": 10, "timeout": 4})]


def test_provider_timeout_is_not_silently_converted():
    ticker = FakeTicker("EXM", history_error=TimeoutError("provider timed out"))
    provider = YahooFinanceProvider(ticker_factory=lambda _: ticker)
    with pytest.raises(TimeoutError, match="timed out"):
        provider.get_history("EXM")
