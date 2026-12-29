"""Deterministic market-regime and market-nature classification.

This is an explainable baseline, not a trained predictive model. It requires
validated daily close prices and intentionally returns insufficient_data rather
than manufacturing a regime when history is inadequate.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


MIN_OBSERVATIONS = 61


def classify_market(frame: pd.DataFrame, volatility_threshold: float = 0.35) -> dict[str, Any]:
    """Classify a benchmark/index series as bull, bear, sideways or volatile."""
    if not np.isfinite(volatility_threshold) or not 0.05 <= volatility_threshold <= 1.0:
        raise ValueError("volatility_threshold must be between 0.05 and 1.0")
    if frame is None or frame.empty or "Close" not in frame.columns:
        return _unavailable("missing_close_history")

    close = pd.to_numeric(frame["Close"], errors="coerce")
    close = close.replace([np.inf, -np.inf], np.nan).dropna()
    close = close[close > 0]
    close = close[~close.index.duplicated(keep="last")].sort_index()
    if len(close) < MIN_OBSERVATIONS:
        return _unavailable("insufficient_history", observations=len(close))

    returns = close.pct_change().dropna()
    ema20 = close.ewm(span=20, adjust=False).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    return_20d = float(close.pct_change(20).iloc[-1])
    return_60d = float(close.pct_change(60).iloc[-1])
    annualized_volatility = float(returns.tail(60).std(ddof=1) * np.sqrt(252))

    if not np.isfinite(annualized_volatility):
        return _unavailable("invalid_volatility_estimate", observations=len(close))

    trend_up = float(ema20.iloc[-1]) > float(ema50.iloc[-1])
    trend_down = float(ema20.iloc[-1]) < float(ema50.iloc[-1])
    high_volatility = annualized_volatility >= volatility_threshold

    if high_volatility:
        regime = "volatile"
    elif trend_up and return_20d > 0 and return_60d > 0:
        regime = "bull"
    elif trend_down and return_20d < 0 and return_60d < 0:
        regime = "bear"
    else:
        regime = "sideways"

    trend = "uptrend" if trend_up else "downtrend" if trend_down else "flat"
    momentum = "positive" if return_20d > 0 else "negative" if return_20d < 0 else "neutral"
    volatility = "high" if high_volatility else "normal"

    # Confidence is evidence agreement, not a probability of future returns.
    evidence = [trend_up and return_20d > 0 and return_60d > 0,
                trend_down and return_20d < 0 and return_60d < 0]
    agreement = max(sum(bool(x) for x in evidence), 1 if regime == "volatile" else 0)
    confidence = "high" if agreement and not high_volatility else "moderate" if agreement or regime == "sideways" else "low"

    return {
        "available": True,
        "label": regime,
        "market_nature": {
            "trend": trend,
            "momentum": momentum,
            "volatility": volatility,
        },
        "confidence": confidence,
        "confidence_is_probability": False,
        "metrics": {
            "return_20d": return_20d,
            "return_60d": return_60d,
            "annualized_volatility": annualized_volatility,
            "ema20": float(ema20.iloc[-1]),
            "ema50": float(ema50.iloc[-1]),
            "observations": int(len(close)),
        },
        "method": "EMA20/EMA50, 20/60-day returns and 60-day annualized realized volatility",
        "volatility_threshold": float(volatility_threshold),
    }


def _unavailable(reason: str, observations: int = 0) -> dict[str, Any]:
    return {
        "available": False,
        "label": "unknown",
        "market_nature": {
            "trend": "unknown",
            "momentum": "unknown",
            "volatility": "unknown",
        },
        "confidence": "none",
        "confidence_is_probability": False,
        "reason": reason,
        "metrics": {"observations": int(observations)},
        "method": "insufficient validated market data",
    }
