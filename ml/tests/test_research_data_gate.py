import numpy as np
import pandas as pd
import pytest

from services.research_pipeline import ResearchPipeline


def _history(end=None, count: int = 140) -> pd.DataFrame:
    # Keep the clean-data fixture fresh whenever CI runs, not just on the
    # date this test was originally written.
    end = end if end is not None else pd.Timestamp.now(tz="UTC").normalize()
    index = pd.date_range(end=end, periods=count, freq="B", tz="UTC")
    return pd.DataFrame({"Close": np.linspace(100, 120, count)}, index=index)


def test_validated_history_accepts_clean_fresh_data():
    clean, quality = ResearchPipeline._validated_history(_history(), "ABC.NS")
    assert len(clean) == 140
    assert quality["validated"]["status"] == "clean"
    assert quality["normalization_applied"] is False


def test_validated_history_normalizes_duplicate_unsorted_and_invalid_rows():
    frame = _history()
    frame = pd.concat([frame.iloc[::-1], frame.iloc[[-1]]])
    frame.iloc[0, 0] = np.nan
    clean, quality = ResearchPipeline._validated_history(frame, "ABC.NS")
    assert clean.index.is_monotonic_increasing
    assert clean.index.is_unique
    assert clean["Close"].gt(0).all()
    assert quality["raw"]["status"] == "degraded"
    assert quality["validated"]["status"] == "clean"
    assert quality["normalization_applied"] is True


def test_validated_history_rejects_stale_data():
    stale = _history(end="2026-12-01")
    with pytest.raises(ValueError, match="quality gate rejected"):
        ResearchPipeline._validated_history(stale, "ABC.NS")


def test_validated_history_rejects_insufficient_history():
    short = _history(count=30)
    with pytest.raises(ValueError, match="At least 60"):
        ResearchPipeline._validated_history(short, "ABC.NS")
