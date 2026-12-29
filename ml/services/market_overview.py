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
        regime_label = market.get("label", "unknown")
        breadth_state = (sectors.get("breadth") or {}).get("state", "unknown")
        if regime_label in {"bull", "bear"} and breadth_state in {"broad_strength", "broad_weakness"}:
            market_alignment = (
                "aligned" if (regime_label == "bull" and breadth_state == "broad_strength")
                or (regime_label == "bear" and breadth_state == "broad_weakness")
                else "divergent"
            )
        else:
            market_alignment = "mixed_or_unavailable"
        return {
            "available": ready,
            "as_of": datetime.now(timezone.utc).isoformat(),
            "market_regime": market,
            "sector_rotation": sectors,
            "market_alignment": {
                "state": market_alignment,
                "regime": regime_label,
                "sector_breadth": breadth_state,
                "interpretation": "context_only_not_a_trade_signal",
            },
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
