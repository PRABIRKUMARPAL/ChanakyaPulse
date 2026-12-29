import numpy as np
import pandas as pd
import pytest

from services.regime_validation import walk_forward_regime_report


def _prices(count=320):
    first = 100 * np.cumprod(np.full(100, 1.003))
    second = first[-1] * np.cumprod(np.full(100, 0.997))
    third = second[-1] * np.cumprod(np.full(120, 1.001))
    values = np.concatenate([first, second, third])[:count]
    return pd.DataFrame(
        {"Close": values},
        index=pd.date_range("2024-01-01", periods=len(values), freq="B"),
    )


def test_walk_forward_report_uses_chronological_samples():
    result = walk_forward_regime_report(_prices(), min_history=100, step=5)
    assert result["available"] is True
    assert result["samples"] > 0
    assert result["method"].startswith("expanding-window")
    assert sum(result["regime_counts"].values()) == result["samples"]


def test_walk_forward_report_has_forward_outcome_diagnostics():
    result = walk_forward_regime_report(_prices(), min_history=100, step=5)
    assert result["regime_metrics"]
    for metrics in result["regime_metrics"].values():
        assert "samples" in metrics
        assert "forward_5d" in metrics
        assert 0 <= metrics["forward_5d"]["positive_fraction"] <= 1


def test_walk_forward_rejects_insufficient_history():
    result = walk_forward_regime_report(_prices(100), min_history=100)
    assert result["available"] is False
    assert result["reason"] == "insufficient_history_for_walk_forward"


def test_walk_forward_rejects_invalid_horizons():
    with pytest.raises(ValueError):
        walk_forward_regime_report(_prices(), horizons=(5, 0))


def test_walk_forward_does_not_mutate_input_frame():
    frame = _prices()
    original = frame.copy(deep=True)
    walk_forward_regime_report(frame, min_history=100, step=10)
    pd.testing.assert_frame_equal(frame, original)


def test_walk_forward_reports_downside_and_range_statistics():
    result = walk_forward_regime_report(_prices(), min_history=100, step=5)
    for metrics in result["regime_metrics"].values():
        stats = metrics["forward_5d"]
        assert 0 <= stats["negative_fraction"] <= 1
        assert stats["worst_return"] <= stats["best_return"]
        assert stats["worst_return"] <= stats["mean_return"] <= stats["best_return"]


def test_walk_forward_reports_regime_stability_and_transitions():
    result = walk_forward_regime_report(_prices(), min_history=100, step=5)
    assert result["transition_rate"] >= 0
    assert sum(result["transition_pairs"].values()) == result["regime_transitions"]
    stability = result["regime_stability"]
    assert stability["segments"] >= 1
    assert stability["max_consecutive_samples"] >= stability["median_consecutive_samples"]
    assert stability["mean_consecutive_samples"] > 0
