import asyncio
import numpy as np
import pandas as pd
import pytest
from unittest.mock import patch, Mock

from services.news_sentiment import NewsSentimentAnalyzer
from services.pro_predictor import StockPredictor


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
    stooq_csv = "\\n".join([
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
