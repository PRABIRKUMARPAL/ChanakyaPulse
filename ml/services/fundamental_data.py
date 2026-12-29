"""Normalized fundamental metrics adapter with explicit coverage reporting."""
from __future__ import annotations

import asyncio
import logging
import math
from datetime import datetime, timezone
from typing import Any

import yfinance as yf

logger = logging.getLogger(__name__)

METRIC_FIELDS = {
    "market_cap": "marketCap", "trailing_pe": "trailingPE",
    "forward_pe": "forwardPE", "price_to_book": "priceToBook",
    "enterprise_to_ebitda": "enterpriseToEbitda", "return_on_equity": "returnOnEquity",
    "profit_margin": "profitMargins", "operating_margin": "operatingMargins",
    "revenue_growth": "revenueGrowth", "earnings_growth": "earningsGrowth",
    "debt_to_equity": "debtToEquity", "current_ratio": "currentRatio",
    "free_cash_flow": "freeCashflow", "dividend_yield": "dividendYield",
}


class FundamentalDataService:
    """Fetch Yahoo Finance company metrics without inventing missing values."""

    @staticmethod
    def _normalize_info(info: Any) -> dict[str, float]:
        if not isinstance(info, dict):
            return {}
        metrics: dict[str, float] = {}
        for normalized, provider_key in METRIC_FIELDS.items():
            value = info.get(provider_key)
            if isinstance(value, bool) or value is None:
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if math.isfinite(number):
                metrics[normalized] = number
        return metrics

    @classmethod
    def _fetch_sync(cls, symbol: str) -> dict[str, Any]:
        info = yf.Ticker(symbol).info
        metrics = cls._normalize_info(info)
        missing = [key for key in METRIC_FIELDS if key not in metrics]
        available = bool(metrics)
        return {
            "symbol": symbol,
            "available": available,
            "status": "available" if len(metrics) >= 8 else "partial" if available else "unavailable",
            "source": "Yahoo Finance",
            "as_of": datetime.now(timezone.utc).isoformat(),
            "metrics": metrics,
            "available_metric_count": len(metrics),
            "expected_metric_count": len(METRIC_FIELDS),
            "coverage": round(len(metrics) / len(METRIC_FIELDS), 3),
            "missing_metrics": missing,
            **({"reason": "provider_returned_no_supported_fundamental_metrics"} if not available else {}),
            "limitations": [
                "Provider fields may be delayed, missing, or revised.",
                "Ratios are not adjusted for sector differences.",
                "This dataset is not an intrinsic valuation or investment recommendation.",
            ],
        }

    async def fetch(self, symbol: str) -> dict[str, Any]:
        normalized = symbol.strip().upper()
        if not normalized or len(normalized) > 20:
            raise ValueError("A valid ticker symbol is required")
        loop = asyncio.get_running_loop()
        try:
            return await loop.run_in_executor(None, self._fetch_sync, normalized)
        except Exception as exc:
            logger.warning("Fundamental data unavailable for %s: %s", normalized, exc)
            return {
                "symbol": normalized, "available": False, "status": "unavailable",
                "source": "Yahoo Finance", "as_of": datetime.now(timezone.utc).isoformat(),
                "metrics": {}, "available_metric_count": 0,
                "expected_metric_count": len(METRIC_FIELDS), "coverage": 0.0,
                "missing_metrics": list(METRIC_FIELDS), "reason": "provider_request_failed",
                "limitations": ["Provider fields may be delayed, missing, or revised."],
            }
