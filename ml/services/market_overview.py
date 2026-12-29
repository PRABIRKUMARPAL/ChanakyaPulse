"""Unified market-state service for the autonomous trader research layer."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from services.market_intelligence import classify_market


class MarketOverview:
    """Combine benchmark regime and sector rotation without issuing trade signals."""

    def __init__(self, predictor, sector_market_data):
        self.predictor = predictor
        self.sector_market_data = sector_market_data

    async def analyze(self) -> dict[str, Any]:
        benchmark_task = self.predictor.get_historical_data("^NSEI", "2y")
        sectors_task = self.sector_market_data.analyze()
        benchmark_result, sectors_result = await asyncio.gather(
            benchmark_task, sectors_task, return_exceptions=True
        )

        if isinstance(benchmark_result, BaseException):
            market = {
                "available": False,
                "label": "unknown",
                "reason": "benchmark_data_unavailable",
            }
            benchmark_source = "unavailable"
        else:
            market = classify_market(benchmark_result)
            benchmark_source = benchmark_result.attrs.get("data_source", "unknown")

        if isinstance(sectors_result, BaseException):
            sectors = {
                "available": False,
                "reason": "sector_analysis_unavailable",
                "sectors": [],
                "breadth": None,
            }
        else:
            sectors = sectors_result

        ready = bool(market.get("available") and sectors.get("available"))
        return {
            "available": ready,
            "as_of": datetime.now(timezone.utc).isoformat(),
            "market_regime": market,
            "sector_rotation": sectors,
            "data_sources": {
                "benchmark": benchmark_source,
                "sectors": sectors.get("data_source", "unknown"),
            },
            "trading_permission": "research_only",
            "limitations": [
                "This endpoint provides market context, not an entry, exit or order instruction.",
                "Sector coverage depends on provider availability for each configured index symbol.",
                "Historical relative strength and regime labels do not predict future returns.",
            ],
        }
