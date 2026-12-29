import numpy as np
import pandas as pd
import pytest

from services.regime_sensitivity import volatility_threshold_sensitivity


def _history(count=260):
    rng = np.random.default_rng(17)
    returns = rng.normal(0.0004, 0.018, count)
    close = 100 * np.cumprod(1 + returns)
    return pd.DataFrame(
        {"Close": close},
        index=pd.date_range("2024-01-01", periods=count, freq="B"),
    )


def test_threshold_sensitivity_reports_all_requested_thresholds():
    result = volatility_threshold_sensitivity(
        _history(), thresholds=(0.25, 0.30, 0.35, 0.40), min_history=100, step=5
    )
    assert result["available"] is True
    assert result["baseline_threshold"] == 0.35
    assert [row["threshold"] for row in result["thresholds"]] == [
        0.25, 0.30, 0.35, 0.40
    ]
    assert all(0 <= row["agreement_with_baseline"] <= 1 for row in result["thresholds"])


def test_threshold_sensitivity_adds_baseline_if_omitted():
    result = volatility_threshold_sensitivity(
        _history(), thresholds=(0.25, 0.45), min_history=100, step=10
    )
    assert 0.35 in [row["threshold"] for row in result["thresholds"]]


def test_threshold_sensitivity_handles_insufficient_history():
    result = volatility_threshold_sensitivity(
        _history(80), min_history=100
    )
    assert result["available"] is False
    assert result["reason"] == "insufficient_history"


def test_threshold_sensitivity_rejects_invalid_thresholds():
    with pytest.raises(ValueError):
        volatility_threshold_sensitivity(_history(), thresholds=(0.2, 1.2))


def test_threshold_sensitivity_does_not_mutate_input():
    frame = _history()
    original = frame.copy(deep=True)
    volatility_threshold_sensitivity(frame, min_history=100, step=10)
    pd.testing.assert_frame_equal(frame, original)
