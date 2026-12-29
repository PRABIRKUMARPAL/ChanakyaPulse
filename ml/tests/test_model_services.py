import asyncio
import numpy as np
import pandas as pd
import pytest
from unittest.mock import patch, Mock

from services.news_sentiment import NewsSentimentAnalyzer
from services.pro_predictor import StockPredictor
from services.research_pipeline import ResearchPipeline


class FakeMLflow:
    def log_metric(self, key, value):
        pass

    def log_param(self, key, value):
        pass


class FakeClassifier:
    def __call__(self, text, truncation=True):
        return [{"label": "LABEL_2", "score": 0.93}]


def test_label_mapping():
    assert NewsSentimentAnalyzer._normalize_label("LABEL_0") == "negative"
    assert NewsSentimentAnalyzer._normalize_label("LABEL_1") == "neutral"
    assert NewsSentimentAnalyzer._normalize_label("LABEL_2") == "positive"
    with pytest.raises(ValueError):
        NewsSentimentAnalyzer._normalize_label("LABEL_9")


def test_sentiment_inference():
    analyzer = NewsSentimentAnalyzer(FakeMLflow())
    analyzer.classifier = FakeClassifier()
    analyzer.model_loaded = True
    result = asyncio.run(analyzer.analyze_sentiment("Revenue increased."))
    assert result["sentiment"] == "positive"
    assert result["confidence"] == pytest.approx(0.93)


def make_predictor():
    predictor = StockPredictor(FakeMLflow())
    dates = pd.date_range("2024-01-01", periods=300, freq="B")
    prices = 100 * np.exp(np.cumsum(np.full(300, 0.0005)))
    frame = pd.DataFrame({"Close": prices}, index=dates)

    async def history(symbol, period="2y"):
        return frame

    predictor.get_historical_data = history
    return predictor


def test_forecast_shape():
    result = asyncio.run(make_predictor().forecast("TEST", days=10))
    assert len(result["forecast_mean"]) == 10
    assert len(result["confidence_intervals"]["lower_95"]) == 10


def test_monte_carlo_risk_metrics():
    result = asyncio.run(
        make_predictor().monte_carlo_simulation("TEST", simulations=200, days=20)
    )
    assert 0 <= result["probabilities"]["profit"] <= 1
    assert result["risk_metrics"]["worst_simulated_max_drawdown"] <= 0


def test_invalid_forecast_horizon():
    with pytest.raises(ValueError):
        asyncio.run(make_predictor().forecast("TEST", days=0))


def test_stooq_fallback_when_yahoo_returns_empty():
    predictor = StockPredictor(FakeMLflow())
    stooq_csv = "\n".join([
        "Date,Open,High,Low,Close,Volume",
        "2026-01-02,100,102,99,101,100000",
        "2026-01-05,101,103,100,102,110000",
    ])
    response = Mock()
    response.text = stooq_csv
    response.raise_for_status.return_value = None

    with patch("services.pro_predictor.yf.Ticker") as ticker, patch(
        "services.pro_predictor.requests.get", return_value=response
    ) as get:
        ticker.return_value.history.return_value = pd.DataFrame()
        result = asyncio.run(predictor.get_historical_data("AAPL", "2y"))

    assert len(result) == 2
    assert result.attrs["data_source"] == "stooq"
    get.assert_called_once()


def test_nse_symbol_does_not_guess_stooq_mapping():
    with pytest.raises(ValueError, match="not configured for NSE"):
        StockPredictor._stooq_symbol("RELIANCE.NS")


def test_nse_stock_history_normalizes_date1_and_close_price():
    raw = pd.DataFrame({
        "DATE1": ["29-Dec-2026", "28-Dec-2026"],
        "CLOSE_PRICE": ["1450.50", "1442.25"],
        "OPEN_PRICE": ["1440.00", "1435.00"],
        "TTL_TRD_QNTY": ["1000", "1200"],
    })
    result = StockPredictor._normalize_nse_frame(raw, "RELIANCE.NS")

    assert list(result["Close"]) == [1442.25, 1450.50]
    assert result.attrs["data_source"] == "nse_jugaad_data"
    assert result.index.is_monotonic_increasing


def test_nse_index_history_normalizes_historical_date_and_index_close():
    raw = pd.DataFrame({
        "HistoricalDate": ["29-Dec-2026", "28-Dec-2026"],
        "Index Close": ["26000.00", "25900.00"],
    })
    result = StockPredictor._normalize_nse_frame(raw, "^NSEI")

    assert list(result["Close"]) == [25900.00, 26000.00]
    assert result.attrs["data_source"] == "nse_jugaad_data"


def test_research_rsi_is_neutral_for_flat_prices():
    frame = pd.DataFrame({"Close": np.full(80, 100.0)}, index=pd.date_range("2026-01-01", periods=80))
    assert ResearchPipeline._indicators(frame)["rsi14"] == pytest.approx(50.0)


def test_research_rsi_reaches_100_for_only_gains():
    frame = pd.DataFrame({"Close": np.arange(100.0, 180.0)}, index=pd.date_range("2026-01-01", periods=80))
    assert ResearchPipeline._indicators(frame)["rsi14"] == pytest.approx(100.0)


def test_research_rsi_reaches_zero_for_only_losses():
    frame = pd.DataFrame({"Close": np.arange(180.0, 100.0, -1.0)}, index=pd.date_range("2026-01-01", periods=80))
    assert ResearchPipeline._indicators(frame)["rsi14"] == pytest.approx(0.0)



def test_correlation_uses_returns_not_price_levels():
    from services.correlation_finder import CorrelationFinder

    finder = CorrelationFinder(FakeMLflow())
    dates = pd.date_range("2025-01-01", periods=80, freq="B")
    # Both price series trend upward, but their daily returns are intentionally
    # different. Correlation must be calculated from aligned returns.
    a = pd.Series(100 * np.exp(np.linspace(0, 1, 80)), index=dates)
    shocks = np.tile([0.01, -0.005, 0.002, -0.008], 20)
    b = pd.Series(200 * np.exp(np.cumsum(shocks)), index=dates)

    async def fake_get(symbol, period="1y"):
        return {"A": a, "B": b}[symbol]

    finder.get_stock_data = fake_get
    result = asyncio.run(finder.find_related_stocks(["A", "B"]))

    expected = pd.concat([a.rename("A"), b.rename("B")], axis=1).pct_change(fill_method=None).dropna().corr()
    assert result["method"] == "Pearson correlation of aligned daily percentage returns"
    assert result["observations"] == 79
    assert result["correlation_matrix"]["A"]["B"] == pytest.approx(expected.loc["A", "B"])


def test_correlation_cache_expires_and_returns_copies():
    from services.correlation_finder import CorrelationFinder
    import time

    finder = CorrelationFinder(FakeMLflow())
    dates = pd.date_range("2026-01-01", periods=3, freq="D")
    original = pd.Series([100.0, 101.0, 102.0], index=dates)
    finder.cache["TEST_1y"] = {
        "data": original.copy(),
        "cached_at": time.monotonic(),
    }

    # Exercise the cache path without depending on network access.
    import unittest.mock
    with unittest.mock.patch("services.correlation_finder.yf.Ticker", side_effect=AssertionError("unexpected fetch")):
        first = asyncio.run(finder.get_stock_data("TEST", "1y"))
    first.iloc[0] = -1
    second = asyncio.run(finder.get_stock_data("TEST", "1y"))
    assert second.iloc[0] == 100.0

    finder.cache["TEST_1y"]["cached_at"] -= finder.cache_ttl_seconds + 1
    with unittest.mock.patch("services.correlation_finder.yf.Ticker") as ticker:
        ticker.return_value.history.return_value = pd.DataFrame({"Close": [110.0]}, index=[dates[-1]])
        refreshed = asyncio.run(finder.get_stock_data("TEST", "1y"))
    assert refreshed.iloc[0] == 110.0



def test_market_history_normalizes_yahoo_multiindex_and_removes_invalid_rows():
    raw = pd.DataFrame(
        {("Close", "AAPL"): [100.0, float("inf"), -1.0, 103.0]},
        index=["2026-01-02", "2026-01-03", "2026-01-04", "2026-01-05"],
    )
    result = StockPredictor._normalize_history(raw, "AAPL", "yahoo_finance")

    assert list(result["Close"]) == [100.0, 103.0]
    assert result.index.is_monotonic_increasing
    assert result.attrs["data_source"] == "yahoo_finance"


def test_market_history_keeps_latest_duplicate_date_and_drops_bad_dates():
    raw = pd.DataFrame(
        {"Close": ["100", "101", "bad", "102"]},
        index=["2026-01-02", "2026-01-02", "not-a-date", "2026-01-05"],
    )
    result = StockPredictor._normalize_history(raw, "TEST", "test_provider")

    assert list(result["Close"]) == [101.0, 102.0]
    assert result.index.is_unique
    assert result.index.is_monotonic_increasing
