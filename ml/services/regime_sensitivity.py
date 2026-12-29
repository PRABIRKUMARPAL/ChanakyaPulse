"""Threshold sensitivity diagnostics for the market-regime baseline."""
from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from services.market_intelligence import classify_market


def volatility_threshold_sensitivity(
    frame: pd.DataFrame,
    thresholds: Iterable[float] = (0.25, 0.30, 0.35, 0.40, 0.45),
    min_history: int = 120,
    step: int = 5,
    baseline_threshold: float = 0.35,
) -> dict[str, Any]:
    """Measure how regime labels change across volatility cutoffs.

    This is a robustness diagnostic, not an optimizer. It does not select a
    profitable threshold or use future returns to tune parameters.
    """
    values = sorted({float(value) for value in thresholds})
    if not values or any(not 0.05 <= value <= 1.0 for value in values):
        raise ValueError("thresholds must be between 0.05 and 1.0")
    if not 0.05 <= baseline_threshold <= 1.0:
        raise ValueError("baseline_threshold must be between 0.05 and 1.0")
    if min_history < 61 or step < 1:
        raise ValueError("min_history must be >= 61 and step must be >= 1")
    if baseline_threshold not in values:
        values.append(float(baseline_threshold))
        values.sort()

    if frame is None or frame.empty or "Close" not in frame.columns:
        return {"available": False, "reason": "missing_close_history", "samples": 0}

    close = pd.to_numeric(frame["Close"], errors="coerce")
    close = close.replace([float("inf"), float("-inf")], float("nan")).dropna()
    close = close[close > 0]
    close = close[~close.index.duplicated(keep="last")].sort_index()
    if len(close) < min_history:
        return {
            "available": False,
            "reason": "insufficient_history",
            "observations": int(len(close)),
            "samples": 0,
        }

    labels: dict[float, list[str]] = {value: [] for value in values}
    for end in range(min_history, len(close) + 1, step):
        history = pd.DataFrame({"Close": close.iloc[:end].values}, index=close.index[:end])
        for threshold in values:
            result = classify_market(history, volatility_threshold=threshold)
            if result.get("available"):
                labels[threshold].append(result["label"])

    baseline = labels[float(baseline_threshold)]
    if not baseline:
        return {
            "available": False,
            "reason": "no_valid_sensitivity_samples",
            "observations": int(len(close)),
            "samples": 0,
        }

    reports = []
    for threshold in values:
        current = labels[threshold]
        comparable = min(len(baseline), len(current))
        matches = sum(
            baseline[index] == current[index] for index in range(comparable)
        )
        reports.append({
            "threshold": threshold,
            "samples": len(current),
            "volatile_fraction": (
                sum(label == "volatile" for label in current) / len(current)
                if current else 0.0
            ),
            "agreement_with_baseline": matches / comparable if comparable else 0.0,
            "regime_counts": {
                regime: sum(label == regime for label in current)
                for regime in ("bull", "bear", "sideways", "volatile")
            },
        })

    return {
        "available": True,
        "method": "expanding-window threshold sensitivity; no parameter optimization",
        "baseline_threshold": float(baseline_threshold),
        "samples": len(baseline),
        "step_sessions": step,
        "thresholds": reports,
        "interpretation": "Sensitivity shows threshold dependence, not predictive accuracy.",
    }
