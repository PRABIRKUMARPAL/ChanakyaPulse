import numpy as np
import pandas as pd

from services.sector_strength import analyze_sector_strength


def _history(daily_return: float, count: int = 150) -> pd.DataFrame:
    close = 100 * np.cumprod(np.full(count, 1 + daily_return))
    return pd.DataFrame(
        {"Close": close},
        index=pd.date_range("2026-01-01", periods=count, freq="B"),
    )


def test_sector_strength_ranks_outperformers_first():
    result = analyze_sector_strength(
        {
            "IT": _history(0.003),
            "BANK": _history(0.001),
            "AUTO": _history(-0.001),
        },
        _history(0.001),
    )
    assert result["available"] is True
    assert result["sectors"][0]["sector"] == "IT"
    assert result["sectors"][-1]["sector"] == "AUTO"
    assert result["sectors"][0]["rank"] == 1


def test_sector_strength_reports_breadth():
    result = analyze_sector_strength(
        {"IT": _history(0.003), "AUTO": _history(-0.001)},
        _history(0.001),
    )
    assert result["breadth"]["sectors_analyzed"] == 2
    assert result["breadth"]["strong_sectors"] == 1
    assert result["breadth"]["weak_sectors"] == 1


def test_sector_strength_rejects_insufficient_benchmark_data():
    result = analyze_sector_strength(
        {"IT": _history(0.003)},
        _history(0.001, count=40),
    )
    assert result["available"] is False
    assert result["reason"] == "insufficient_benchmark_history"


def test_sector_strength_skips_invalid_sector_history():
    invalid = pd.DataFrame({"Open": np.arange(100)})
    result = analyze_sector_strength(
        {"IT": invalid, "BANK": _history(0.002)},
        _history(0.001),
    )
    assert result["available"] is True
    assert [item["sector"] for item in result["sectors"]] == ["BANK"]


def test_sector_strength_handles_no_usable_sector_data():
    result = analyze_sector_strength(
        {"IT": pd.DataFrame({"Close": [100.0] * 10})},
        _history(0.001),
    )
    assert result["available"] is False
    assert result["reason"] == "no_sector_has_sufficient_valid_history"


def test_sector_strength_requires_common_aligned_sessions():
    benchmark = _history(0.001, count=100)
    sector = _history(0.003, count=100)
    sector.index = pd.date_range("2027-01-01", periods=100, freq="B")
    result = analyze_sector_strength({"IT": sector}, benchmark)
    assert result["available"] is False
    assert result["reason"] == "no_sector_has_sufficient_valid_history"


def test_sector_strength_uses_common_dates_for_relative_performance():
    benchmark = _history(0.001, count=150)
    sector = _history(0.003, count=150)
    sector = sector.iloc[10:].copy()
    result = analyze_sector_strength({"IT": sector}, benchmark)
    assert result["available"] is True
    assert result["sectors"][0]["sector"] == "IT"
    assert result["sectors"][0]["relative_strength_60d"] > 0


def test_sector_strength_classifies_breadth_as_broad_strength():
    result = analyze_sector_strength(
        {f"SECTOR_{i}": _history(0.004) for i in range(4)},
        _history(0.001),
    )
    assert result["breadth"]["state"] == "broad_strength"
    assert result["breadth"]["strong_sector_fraction"] == 1.0
    assert result["breadth"]["weak_sector_fraction"] == 0.0


def test_sector_strength_classifies_breadth_as_broad_weakness():
    result = analyze_sector_strength(
        {f"SECTOR_{i}": _history(-0.002) for i in range(4)},
        _history(0.001),
    )
    assert result["breadth"]["state"] == "broad_weakness"
    assert result["breadth"]["weak_sector_fraction"] == 1.0


def test_sector_strength_marks_divergent_breadth_as_mixed():
    result = analyze_sector_strength(
        {"UP": _history(0.004), "DOWN": _history(-0.002)},
        _history(0.001),
    )
    assert result["breadth"]["state"] == "mixed"
    assert result["breadth"]["interpretation"] == "descriptive_sector_participation_not_a_trade_signal"
