import pandas as pd

from services.sector_market_data import NSE_SECTOR_INDICES, SectorMarketData


def test_sector_index_mapping_contains_major_nse_sectors():
    assert "NIFTY BANK" in NSE_SECTOR_INDICES
    assert "NIFTY IT" in NSE_SECTOR_INDICES
    assert all(symbol.startswith("^") for symbol in NSE_SECTOR_INDICES.values())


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
