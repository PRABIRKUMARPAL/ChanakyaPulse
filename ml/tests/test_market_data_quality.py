from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd
import pytest

from services.market_data_quality import market_history_quality


def test_quality_reports_clean_recent_history():
    now = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
    index = pd.date_range(end=pd.Timestamp(now), periods=100, freq="B")
    frame = pd.DataFrame({"Close": np.linspace(100, 120, 100)}, index=index)
    result = market_history_quality(frame, now=now)
    assert result["available"] is True
    assert result["status"] == "clean"
    assert result["fresh"] is True
    assert result["invalid_price_rows"] == 0


def test_quality_reports_duplicate_unsorted_and_invalid_rows():
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=1)
    index = [old, old - timedelta(days=1), old]
    frame = pd.DataFrame({"Close": [100.0, 0.0, 102.0]}, index=index)
    result = market_history_quality(frame, now=now)
    assert result["status"] == "degraded"
    assert result["duplicate_dates"] == 1
    assert result["chronological_order"] is False
    assert result["invalid_price_rows"] == 1


def test_quality_rejects_stale_history():
    now = datetime.now(timezone.utc)
    frame = pd.DataFrame({"Close": [100.0]}, index=[now - timedelta(days=10)])
    result = market_history_quality(frame, now=now)
    assert result["fresh"] is False
    assert result["status"] == "degraded"


def test_quality_handles_missing_and_invalid_history():
    assert market_history_quality(pd.DataFrame({"Open": [1]}))["reason"] == "missing_close_history"
    frame = pd.DataFrame({"Close": [0.0, np.nan]})
    result = market_history_quality(frame)
    assert result["available"] is False
    assert result["reason"] == "no_valid_positive_close_prices"


def test_quality_requires_positive_staleness_limit():
    with pytest.raises(ValueError):
        market_history_quality(pd.DataFrame({"Close": [1]}), max_staleness_days=0)
