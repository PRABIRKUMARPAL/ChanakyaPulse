import pandas as pd

from services.sector_market_data import NSE_SECTOR_INDICES, SectorMarketData


def test_sector_index_mapping_contains_major_nse_sectors():
    assert "NIFTY BANK" in NSE_SECTOR_INDICES
    assert "NIFTY IT" in NSE_SECTOR_INDICES
    assert all(symbol.startswith("^") or symbol.endswith(".NS") for symbol in NSE_SECTOR_INDICES.values())


def test_sector_fetch_normalizes_and_filters_invalid_prices(monkeypatch):
    class FakeTicker:
        def history(self, period, auto_adjust):
            return pd.DataFrame(
                {"Close": [100.0, 0.0, float("nan"), 103.0]},
                index=pd.date_range("2026-01-01", periods=4, freq="B"),
            )

    monkeypatch.setattr(
        "services.sector_market_data.yf.Ticker",
        lambda symbol: FakeTicker(),
    )
    frame = SectorMarketData._fetch_one("^CNXIT", "2y")
    assert frame["Close"].tolist() == [100.0, 103.0]
    assert frame.index.is_monotonic_increasing


def test_sector_fetch_returns_empty_when_provider_has_no_data(monkeypatch):
    class FakeTicker:
        def history(self, period, auto_adjust):
            return pd.DataFrame()

    monkeypatch.setattr(
        "services.sector_market_data.yf.Ticker",
        lambda symbol: FakeTicker(),
    )
    frame = SectorMarketData._fetch_one("^CNXIT", "2y")
    assert frame.empty


def test_sector_analysis_uses_ttl_cache(monkeypatch):
    import asyncio
    import numpy as np

    calls = []

    def fake_fetch(symbol, period):
        calls.append(symbol)
        prices = 100 * np.cumprod(np.full(100, 1.001))
        return pd.DataFrame(
            {"Close": prices},
            index=pd.date_range("2026-01-01", periods=100, freq="B"),
        )

    monkeypatch.setattr(SectorMarketData, "_fetch_one", staticmethod(fake_fetch))

    async def run():
        service = SectorMarketData(cache_ttl_seconds=900)
        first = await service.analyze()
        first_call_count = len(calls)
        second = await service.analyze()
        return first, second, first_call_count

    first, second, first_call_count = asyncio.run(run())
    assert first["cache"]["hit"] is False
    assert second["cache"]["hit"] is True
    assert first_call_count == len(NSE_SECTOR_INDICES) + 1
    assert len(calls) == first_call_count


def test_freshness_rejects_stale_history():
    import pandas as pd
    from datetime import datetime, timezone, timedelta

    service = SectorMarketData(max_staleness_days=7)
    old = datetime.now(timezone.utc) - timedelta(days=10)
    frame = pd.DataFrame({"Close": [100.0]}, index=[old])
    assert service._is_fresh(frame) is False


def test_freshness_accepts_recent_history():
    from datetime import datetime, timezone, timedelta

    service = SectorMarketData(max_staleness_days=7)
    recent = datetime.now(timezone.utc) - timedelta(days=1)
    frame = pd.DataFrame({"Close": [100.0]}, index=[recent])
    assert service._is_fresh(frame) is True


def test_freshness_rejects_future_dated_history():
    from datetime import datetime, timezone, timedelta

    service = SectorMarketData(max_staleness_days=7)
    future = datetime.now(timezone.utc) + timedelta(days=1)
    frame = pd.DataFrame({"Close": [100.0]}, index=[future])
    assert service._is_fresh(frame) is False


def test_concurrent_sector_requests_share_one_cache_refresh(monkeypatch):
    import asyncio
    import time
    import numpy as np

    calls = []

    def fake_fetch(symbol, period):
        calls.append(symbol)
        time.sleep(0.01)
        prices = 100 * np.cumprod(np.full(100, 1.001))
        return pd.DataFrame(
            {"Close": prices},
            index=pd.date_range("2026-01-01", periods=100, freq="B"),
        )

    monkeypatch.setattr(SectorMarketData, "_fetch_one", staticmethod(fake_fetch))

    async def run():
        service = SectorMarketData(cache_ttl_seconds=900)
        return await asyncio.gather(service.analyze(), service.analyze(), service.analyze())

    results = asyncio.run(run())
    assert sum(not item["cache"]["hit"] for item in results) == 1
    assert sum(item["cache"]["hit"] for item in results) == 2
    assert len(calls) == len(NSE_SECTOR_INDICES) + 1


def test_sector_analysis_reports_per_index_data_quality(monkeypatch):
    import asyncio
    import numpy as np

    def fake_fetch(symbol, period):
        prices = 100 * np.cumprod(np.full(100, 1.001))
        dates = pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=100)
        return pd.DataFrame({"Close": prices}, index=dates)

    monkeypatch.setattr(SectorMarketData, "_fetch_one", staticmethod(fake_fetch))
    result = asyncio.run(SectorMarketData().analyze())
    assert result["benchmark_fresh"] is True
    assert len(result["data_quality"]) == len(NSE_SECTOR_INDICES)
    assert all(item["status"] == "fresh" for item in result["data_quality"])
    assert all(item["last_observation"] for item in result["data_quality"])
    assert all(item["age_days"] is not None for item in result["data_quality"])


def test_financial_services_uses_yahoo_symbol_for_nifty_fin_service():
    assert NSE_SECTOR_INDICES["NIFTY FINANCIAL SERVICES"] == "NIFTY_FIN_SERVICE.NS"


def test_sector_fetch_normalizes_yahoo_multiindex_close_columns(monkeypatch):
    import numpy as np

    class FakeTicker:
        def history(self, period, auto_adjust):
            columns = pd.MultiIndex.from_tuples(
                [("Close", "^CNXIT"), ("Open", "^CNXIT")]
            )
            return pd.DataFrame(
                np.array([[100.0, 99.0], [101.0, 100.0], [102.0, 101.0]]),
                columns=columns,
                index=pd.date_range("2026-12-24", periods=3, freq="B"),
            )

    monkeypatch.setattr("services.sector_market_data.yf.Ticker", lambda symbol: FakeTicker())
    result = SectorMarketData._fetch_one("^CNXIT", "2y")
    assert list(result.columns) == ["Close"]
    assert result["Close"].tolist() == [100.0, 101.0, 102.0]
