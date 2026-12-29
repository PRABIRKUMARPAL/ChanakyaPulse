import asyncio

import pandas as pd

from services.market_overview import MarketOverview


class FakePredictor:
    async def get_historical_data(self, symbol, period):
        values = [100.0 + index for index in range(100)]
        frame = pd.DataFrame(
            {"Close": values},
            index=pd.date_range("2026-01-01", periods=100, freq="B"),
        )
        frame.attrs["data_source"] = "test_provider"
        return frame


class FakeSectors:
    async def analyze(self):
        return {
            "available": True,
            "sectors": [{"sector": "NIFTY IT", "rank": 1}],
            "breadth": {"sectors_analyzed": 1},
            "data_source": "test_provider",
        }


class FailedSectors:
    async def analyze(self):
        raise RuntimeError("provider unavailable")


def test_market_overview_combines_regime_and_sector_data():
    result = asyncio.run(MarketOverview(FakePredictor(), FakeSectors()).analyze())
    assert result["available"] is True
    assert result["market_regime"]["available"] is True
    assert result["sector_rotation"]["available"] is True
    assert result["data_sources"]["benchmark"] == "test_provider"
    assert result["trading_permission"] == "research_only"


def test_market_overview_preserves_regime_when_sector_provider_fails():
    result = asyncio.run(MarketOverview(FakePredictor(), FailedSectors()).analyze())
    assert result["available"] is False
    assert result["market_regime"]["available"] is True
    assert result["sector_rotation"]["available"] is False


class WeakBreadthSectors:
    async def analyze(self):
        return {
            "available": True,
            "sectors": [{"sector": "NIFTY BANK", "rank": 1}],
            "breadth": {"sectors_analyzed": 10, "state": "broad_weakness"},
            "data_source": "test_provider",
        }


def test_market_overview_flags_bull_regime_with_weak_sector_breadth():
    result = asyncio.run(MarketOverview(FakePredictor(), WeakBreadthSectors()).analyze())
    assert result["market_regime"]["label"] == "bull"
    assert result["market_alignment"]["state"] == "divergent"
    assert result["market_alignment"]["interpretation"] == "context_only_not_a_trade_signal"
