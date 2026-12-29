"""Yahoo Finance adapter for configured NSE sector indices.

Mappings are explicit and isolated here so they can be corrected without
changing analytics. This adapter intentionally does not fall back to US tickers.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import pandas as pd
import yfinance as yf

from services.sector_strength import analyze_sector_strength

logger = logging.getLogger(__name__)

NSE_SECTOR_INDICES = {
    "NIFTY BANK": "^NSEBANK",
    "NIFTY IT": "^CNXIT",
    "NIFTY AUTO": "^CNXAUTO",
    "NIFTY PHARMA": "^CNXPHARMA",
    "NIFTY METAL": "^CNXMETAL",
    "NIFTY REALTY": "^CNXREALTY",
    "NIFTY ENERGY": "^CNXENERGY",
    "NIFTY FMCG": "^CNXFMCG",
    "NIFTY PSU BANK": "^CNXPSUBANK",
    "NIFTY INFRA": "^CNXINFRA",
    "NIFTY MEDIA": "^CNXMEDIA",
    "NIFTY FINANCIAL SERVICES": "^CNXFIN",
}


class SectorMarketData:
    """Fetch configured sector-index histories and calculate relative strength."""

    def __init__(self, period: str = "2y"):
        self.period = period

    @staticmethod
    def _fetch_one(symbol: str, period: str) -> pd.DataFrame:
        frame = yf.Ticker(symbol).history(period=period, auto_adjust=False)
        if frame is None or frame.empty or "Close" not in frame.columns:
            return pd.DataFrame()
        result = frame.copy()
        result.index = pd.to_datetime(result.index, errors="coerce", utc=True).tz_convert(None)
        result = result[~result.index.isna()]
        result["Close"] = pd.to_numeric(result["Close"], errors="coerce")
        result = result.replace([float("inf"), float("-inf")], float("nan"))
        result = result.dropna(subset=["Close"])
        result = result[result["Close"] > 0]
        result = result[~result.index.duplicated(keep="last")].sort_index()
        return result

    async def analyze(self) -> dict[str, Any]:
        loop = asyncio.get_running_loop()
        benchmark_task = loop.run_in_executor(
            None, self._fetch_one, "^NSEI", self.period
        )
        names = list(NSE_SECTOR_INDICES.items())
        sector_tasks = [
            loop.run_in_executor(None, self._fetch_one, symbol, self.period)
            for _, symbol in names
        ]
        fetched = await asyncio.gather(benchmark_task, *sector_tasks, return_exceptions=True)
        benchmark = fetched[0]
        if isinstance(benchmark, BaseException):
            logger.warning("NIFTY 50 benchmark retrieval failed: %s", benchmark)
            benchmark = pd.DataFrame()

        histories: dict[str, pd.DataFrame] = {}
        failed: list[str] = []
        for (name, _), frame in zip(names, fetched[1:]):
            if isinstance(frame, BaseException) or frame is None or frame.empty:
                failed.append(name)
                continue
            histories[name] = frame

        result = analyze_sector_strength(histories, benchmark)
        result["data_source"] = "Yahoo Finance via yfinance"
        result["benchmark_symbol"] = "^NSEI"
        result["sector_symbols"] = {
            name: symbol for name, symbol in names if name in histories
        }
        result["sectors_unavailable"] = failed
        result["data_period"] = self.period
        return result
