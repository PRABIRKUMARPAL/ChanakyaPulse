import numpy as np
import pandas as pd

from services.market_intelligence import classify_market


def _prices(daily_return: float, count: int = 140) -> pd.DataFrame:
    values = 100 * np.cumprod(np.full(count, 1 + daily_return))
    return pd.DataFrame({"Close": values}, index=pd.date_range("2026-01-01", periods=count, freq="B"))


def test_market_classifier_detects_bull_market():
    result = classify_market(_prices(0.002))
    assert result["available"] is True
    assert result["label"] == "bull"
    assert result["market_nature"]["trend"] == "uptrend"
    assert result["market_nature"]["momentum"] == "positive"


def test_market_classifier_detects_bear_market():
    result = classify_market(_prices(-0.002))
    assert result["available"] is True
    assert result["label"] == "bear"
    assert result["market_nature"]["trend"] == "downtrend"


def test_market_classifier_returns_unknown_for_insufficient_history():
    result = classify_market(_prices(0.001, count=30))
    assert result["available"] is False
    assert result["label"] == "unknown"
    assert result["reason"] == "insufficient_history"


def test_market_classifier_rejects_missing_close_column():
    result = classify_market(pd.DataFrame({"Open": [100.0] * 80}))
    assert result["available"] is False
    assert result["reason"] == "missing_close_history"


def test_market_classifier_reports_confidence_not_probability():
    result = classify_market(_prices(0.001))
    assert result["confidence"] in {"low", "moderate", "high"}
    assert result["confidence_is_probability"] is False


def test_market_classifier_requires_61_prices_for_60_session_return():
    insufficient = classify_market(_prices(0.001, count=60))
    sufficient = classify_market(_prices(0.001, count=61))
    assert insufficient["available"] is False
    assert insufficient["reason"] == "insufficient_history"
    assert sufficient["available"] is True
    assert np.isfinite(sufficient["metrics"]["return_60d"])


def test_market_classifier_sorts_history_and_removes_duplicate_dates():
    frame = _prices(0.001, count=100)
    frame = pd.concat([frame.iloc[::-1], frame.iloc[[-1]]])
    result = classify_market(frame)
    assert result["available"] is True
    assert result["label"] == "bull"
    assert result["metrics"]["observations"] == 100
