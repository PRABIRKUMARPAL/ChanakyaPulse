"""Market-history quality diagnostics; never silently treats bad data as a signal."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd


def market_history_quality(
    frame: pd.DataFrame,
    *,
    max_staleness_days: int = 7,
    now: datetime | None = None,
) -> dict[str, Any]:
    if max_staleness_days < 1:
        raise ValueError("max_staleness_days must be positive")
    if frame is None or frame.empty or "Close" not in frame.columns:
        return {"available": False, "status": "unavailable", "reason": "missing_close_history"}

    index = pd.to_datetime(frame.index, errors="coerce", utc=True)
    valid_index = ~index.isna()
    raw_close = pd.to_numeric(frame["Close"], errors="coerce").to_numpy(dtype=float)
    valid_price = np.isfinite(raw_close) & (raw_close > 0)
    valid = valid_index & valid_price
    valid_dates = index[valid]
    ordered_dates = index[valid_index]
    if len(valid_dates) == 0:
        return {
            "available": False, "status": "invalid",
            "reason": "no_valid_positive_close_prices",
            "rows": int(len(frame)), "valid_rows": 0,
            "invalid_price_rows": int((~valid_price).sum()),
            "invalid_date_rows": int((~valid_index).sum()),
        }

    valid_date_series = pd.Series(valid_dates)
    ordered_date_series = pd.Series(ordered_dates)
    duplicate_count = int(ordered_date_series.duplicated(keep="last").sum())
    sorted_ok = bool(ordered_date_series.is_monotonic_increasing)
    raw_ordered_dates = pd.Series(index[valid_index])
    chronological_order = bool(raw_ordered_dates.is_monotonic_increasing)
    unique_dates = valid_date_series.drop_duplicates().sort_values()
    gaps = unique_dates.diff().dropna()
    # A gap above four calendar days usually means at least one missing weekday
    # (holidays/weekends are naturally tolerated by this conservative check).
    large_gaps = gaps[gaps.dt.total_seconds() > 4 * 86400]
    latest = unique_dates.iloc[-1]
    current = pd.Timestamp(now or datetime.now(timezone.utc))
    current = current.tz_localize("UTC") if current.tzinfo is None else current.tz_convert("UTC")
    age_days = (current - latest).total_seconds() / 86400
    fresh = 0 <= age_days <= max_staleness_days
    clean = bool(valid.all() and duplicate_count == 0 and sorted_ok and fresh)
    return {
        "available": True,
        "status": "clean" if clean else "degraded",
        "rows": int(len(frame)),
        "valid_rows": int(valid.sum()),
        "invalid_price_rows": int((~valid_price).sum()),
        "invalid_date_rows": int((~valid_index).sum()),
        "duplicate_dates": duplicate_count,
        "chronological_order": chronological_order,
        "large_gaps_over_4_calendar_days": int(len(large_gaps)),
        "latest_observation": latest.isoformat(),
        "age_days": round(float(age_days), 2),
        "fresh": fresh,
        "max_staleness_days": max_staleness_days,
        "limitations": [
            "Gap detection is conservative and does not use an exchange holiday calendar.",
            "Clean data does not establish predictive accuracy.",
        ],
    }
