"""Walk-forward diagnostics for the explainable market-regime baseline.

This module measures what followed each historical regime label. It does not
claim that regime labels predict returns or calculate classification accuracy,
because there is no independent ground-truth label set.
"""
from __future__ import annotations

from typing import Any, Iterable

import numpy as np
import pandas as pd

from services.market_intelligence import classify_market


def walk_forward_regime_report(
    frame: pd.DataFrame,
    min_history: int = 120,
    step: int = 5,
    horizons: Iterable[int] = (5, 20),
) -> dict[str, Any]:
    """Classify only past data, then summarize subsequent returns by regime."""
    if frame is None or frame.empty or "Close" not in frame.columns:
        return {"available": False, "reason": "missing_close_history", "samples": 0}

    close = pd.to_numeric(frame["Close"], errors="coerce")
    close = close.replace([np.inf, -np.inf], np.nan).dropna()
    close = close[close > 0]
    close = close[~close.index.duplicated(keep="last")].sort_index()

    horizon_values = sorted({int(h) for h in horizons})
    if not horizon_values or min(horizon_values) < 1:
        raise ValueError("horizons must contain positive integers")
    if min_history < 61 or step < 1:
        raise ValueError("min_history must be >= 61 and step must be >= 1")
    max_horizon = max(horizon_values)
    if len(close) < min_history + max_horizon:
        return {
            "available": False,
            "reason": "insufficient_history_for_walk_forward",
            "observations": int(len(close)),
            "samples": 0,
        }

    samples: list[dict[str, Any]] = []
    for end in range(min_history, len(close) - max_horizon + 1, step):
        history = pd.DataFrame({"Close": close.iloc[:end].values}, index=close.index[:end])
        classification = classify_market(history)
        if not classification.get("available"):
            continue
        sample: dict[str, Any] = {
            "as_of": close.index[end - 1].isoformat(),
            "regime": classification["label"],
        }
        for horizon in horizon_values:
            future_return = float(close.iloc[end - 1 + horizon] / close.iloc[end - 1] - 1)
            sample[f"forward_return_{horizon}d"] = future_return
        samples.append(sample)

    if not samples:
        return {
            "available": False,
            "reason": "no_valid_walk_forward_samples",
            "observations": int(len(close)),
            "samples": 0,
        }

    by_regime: dict[str, Any] = {}
    for regime in ("bull", "bear", "sideways", "volatile"):
        rows = [row for row in samples if row["regime"] == regime]
        if not rows:
            continue
        stats: dict[str, Any] = {"samples": len(rows)}
        for horizon in horizon_values:
            values = np.asarray([row[f"forward_return_{horizon}d"] for row in rows], dtype=float)
            stats[f"forward_{horizon}d"] = {
                "mean_return": float(values.mean()),
                "median_return": float(np.median(values)),
                "positive_fraction": float((values > 0).mean()),
                "negative_fraction": float((values < 0).mean()),
                "best_return": float(values.max()),
                "worst_return": float(values.min()),
            }
        by_regime[regime] = stats

    labels = [row["regime"] for row in samples]
    transitions = sum(left != right for left, right in zip(labels, labels[1:]))
    return {
        "available": True,
        "method": "expanding-window walk-forward; labels use past data only",
        "observations": int(len(close)),
        "samples": len(samples),
        "step_sessions": step,
        "forward_horizons_sessions": horizon_values,
        "regime_counts": {
            regime: sum(row["regime"] == regime for row in samples)
            for regime in ("bull", "bear", "sideways", "volatile")
        },
        "regime_transitions": int(transitions),
        "regime_metrics": by_regime,
        "limitations": [
            "Forward returns are descriptive outcomes, not proof of predictive power.",
            "No independent ground-truth regime labels exist, so classification accuracy is not reported.",
            "Results are sensitive to the selected sample period and rule thresholds.",
        ],
    }
