"""Explainable sector-strength and rotation analytics.

The caller supplies sector-index histories and a benchmark history. This module
does not guess ticker mappings or fetch data; provider-specific mappings belong
in a separately validated data adapter.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _valid_close(frame: pd.DataFrame, minimum: int = 61) -> pd.Series | None:
    if frame is None or frame.empty or "Close" not in frame.columns:
        return None
    close = pd.to_numeric(frame["Close"], errors="coerce")
    close = close.replace([np.inf, -np.inf], np.nan).dropna()
    close = close[close > 0]
    close = close[~close.index.duplicated(keep="last")].sort_index()
    return close if len(close) >= minimum else None


def analyze_sector_strength(
    sector_histories: dict[str, pd.DataFrame],
    benchmark_history: pd.DataFrame,
) -> dict[str, Any]:
    """Rank sectors by 20/60-session relative performance vs benchmark."""
    benchmark = _valid_close(benchmark_history)
    if benchmark is None:
        return {
            "available": False,
            "reason": "insufficient_benchmark_history",
            "sectors": [],
            "breadth": None,
        }

    benchmark_return_20d = float(benchmark.pct_change(20).iloc[-1])
    benchmark_return_60d = float(benchmark.pct_change(60).iloc[-1])
    results: list[dict[str, Any]] = []

    for name, frame in (sector_histories or {}).items():
        close = _valid_close(frame)
        if close is None:
            continue
        aligned = pd.concat(
            [benchmark.rename("benchmark"), close.rename("sector")],
            axis=1,
            join="inner",
        ).dropna()
        if len(aligned) < 61:
            continue
        aligned_benchmark_return_20d = float(aligned["benchmark"].pct_change(20).iloc[-1])
        aligned_benchmark_return_60d = float(aligned["benchmark"].pct_change(60).iloc[-1])
        ret20 = float(aligned["sector"].pct_change(20).iloc[-1])
        ret60 = float(aligned["sector"].pct_change(60).iloc[-1])
        relative20 = ret20 - aligned_benchmark_return_20d
        relative60 = ret60 - aligned_benchmark_return_60d
        if not all(np.isfinite(x) for x in (ret20, ret60, relative20, relative60)):
            continue
        results.append({
            "sector": str(name),
            "return_20d": ret20,
            "return_60d": ret60,
            "relative_strength_20d": relative20,
            "relative_strength_60d": relative60,
            "trend": "strong" if relative20 > 0 and relative60 > 0
                     else "weak" if relative20 < 0 and relative60 < 0
                     else "mixed",
        })

    if not results:
        return {
            "available": False,
            "reason": "no_sector_has_sufficient_valid_history",
            "sectors": [],
            "breadth": {"sectors_analyzed": 0},
        }

    results.sort(
        key=lambda item: (item["relative_strength_60d"], item["relative_strength_20d"]),
        reverse=True,
    )
    for rank, item in enumerate(results, start=1):
        item["rank"] = rank

    strong = sum(item["trend"] == "strong" for item in results)
    weak = sum(item["trend"] == "weak" for item in results)
    total = len(results)
    strong_fraction = strong / total
    weak_fraction = weak / total
    breadth_state = (
        "broad_strength" if strong_fraction >= 0.60
        else "broad_weakness" if weak_fraction >= 0.60
        else "mixed"
    )
    return {
        "available": True,
        "benchmark_return_20d": benchmark_return_20d,
        "benchmark_return_60d": benchmark_return_60d,
        "sectors": results,
        "breadth": {
            "sectors_analyzed": total,
            "strong_sectors": strong,
            "weak_sectors": weak,
            "strong_sector_fraction": strong_fraction,
            "weak_sector_fraction": weak_fraction,
            "state": breadth_state,
            "interpretation": "descriptive_sector_participation_not_a_trade_signal",
        },
        "method": "20/60-session price returns and excess returns versus supplied benchmark",
        "limitations": [
            "Sector ticker mappings and data retrieval are supplied by the caller.",
            "Relative strength is historical performance, not a forecast or buy signal.",
            "No transaction costs, liquidity, constituent changes or survivorship bias are modeled.",
        ],
    }
