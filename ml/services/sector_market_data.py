"""Yahoo Finance adapter for configured NSE sector indices.

Mappings are explicit and isolated here so they can be corrected without
changing analytics. This adapter intentionally does not fall back to US tickers.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from copy import deepcopy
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
    "NIFTY FINANCIAL SERVICES": "NIFTY_FIN_SERVICE.NS",
}


class SectorMarketData:
    """Fetch configured sector-index histories and calculate relative strength."""

    def __init__(self, period: str = "2y", cache_ttl_seconds: int = 900, max_staleness_days: int = 7):
        self.period = period
        self.max_staleness_days = max(1, max_staleness_days)
        self.cache_ttl_seconds = max(0, cache_ttl_seconds)
        self._cached_at = 0.0
        self._cached_result: dict[str, Any] | None = None
        self._cache_lock = asyncio.Lock()
        self._fetch_semaphore = asyncio.Semaphore(4)

    @staticmethod
    def _fetch_one(symbol: str, period: str) -> pd.DataFrame:
        frame = yf.Ticker(symbol).history(period=period, auto_adjust=False)
        if frame is None or frame.empty:
            return pd.DataFrame()
        result = frame.copy()
        if isinstance(result.columns, pd.MultiIndex):
            close_columns = [
                column for column in result.columns
                if any(str(part).casefold() == "close" for part in column)
            ]
            if not close_columns:
                return pd.DataFrame()
            result = result.loc[:, close_columns]
            if isinstance(result.columns, pd.MultiIndex):
                result.columns = [
                    next(str(part) for part in column if str(part).casefold() == "close")
                    for column in result.columns
                ]
            result = result.loc[:, ~result.columns.duplicated()]
        if "Close" not in result.columns:
            return pd.DataFrame()
        result.index = pd.to_datetime(result.index, errors="coerce", utc=True).tz_convert(None)
        result = result[~result.index.isna()]
        result["Close"] = pd.to_numeric(result["Close"], errors="coerce")
        result = result.replace([float("inf"), float("-inf")], float("nan"))
        result = result.dropna(subset=["Close"])
        result = result[result["Close"] > 0]
        result = result[~result.index.duplicated(keep="last")].sort_index()
        return result

    def _is_fresh(self, frame: pd.DataFrame) -> bool:
        if frame is None or frame.empty:
            return False
        latest = pd.Timestamp(frame.index.max())
        if latest.tzinfo is None:
            latest = latest.tz_localize("UTC")
        else:
            latest = latest.tz_convert("UTC")
        age_days = (pd.Timestamp(datetime.now(timezone.utc)) - latest).total_seconds() / 86400
        return 0 <= age_days <= self.max_staleness_days

    async def _fetch_limited(self, loop, symbol: str) -> pd.DataFrame:
        async with self._fetch_semaphore:
            return await loop.run_in_executor(
                None, self._fetch_one, symbol, self.period
            )

    async def analyze(self) -> dict[str, Any]:
        async with self._cache_lock:
            now = time.monotonic()
            if self._cached_result is not None and now - self._cached_at < self.cache_ttl_seconds:
                cached = deepcopy(self._cached_result)
                cached["cache"] = {"hit": True, "ttl_seconds": self.cache_ttl_seconds}
                return cached

            loop = asyncio.get_running_loop()
            benchmark_task = self._fetch_limited(loop, "^NSEI")
            names = list(NSE_SECTOR_INDICES.items())
            sector_tasks = [
                self._fetch_limited(loop, symbol) for _, symbol in names
            ]
            fetched = await asyncio.gather(
                benchmark_task, *sector_tasks, return_exceptions=True
            )
            benchmark = fetched[0]
            if isinstance(benchmark, BaseException):
                logger.warning("NIFTY 50 benchmark retrieval failed: %s", benchmark)
                benchmark = pd.DataFrame()
            benchmark_fresh = self._is_fresh(benchmark)
            if not benchmark_fresh:
                benchmark = pd.DataFrame()

            histories: dict[str, pd.DataFrame] = {}
            failed: list[str] = []
            stale: list[str] = []
            data_quality: list[dict[str, Any]] = []
            for (name, symbol), frame in zip(names, fetched[1:]):
                if isinstance(frame, BaseException) or frame is None or frame.empty:
                    failed.append(name)
                    data_quality.append({
                        "sector": name, "symbol": symbol, "status": "unavailable",
                        "last_observation": None, "age_days": None,
                    })
                    continue
                latest = pd.Timestamp(frame.index.max())
                latest_utc = latest.tz_localize("UTC") if latest.tzinfo is None else latest.tz_convert("UTC")
                age_days = max(0.0, (pd.Timestamp(datetime.now(timezone.utc)) - latest_utc).total_seconds() / 86400)
                fresh = self._is_fresh(frame)
                data_quality.append({
                    "sector": name,
                    "symbol": symbol,
                    "status": "fresh" if fresh else "stale",
                    "last_observation": latest.isoformat(),
                    "age_days": round(age_days, 2),
                })
                if not fresh:
                    stale.append(name)
                    continue
                histories[name] = frame

            result = analyze_sector_strength(histories, benchmark)
            result["data_source"] = "Yahoo Finance via yfinance"
            result["benchmark_symbol"] = "^NSEI"
            result["sector_symbols"] = {
                name: symbol for name, symbol in names if name in histories
            }
            result["sectors_unavailable"] = failed
            result["sectors_stale"] = stale
            result["data_quality"] = data_quality
            result["benchmark_fresh"] = benchmark_fresh
            result["max_staleness_days"] = self.max_staleness_days
            result["data_period"] = self.period
            result["cache"] = {"hit": False, "ttl_seconds": self.cache_ttl_seconds}
            self._cached_result = deepcopy(result)
            self._cached_at = time.monotonic()
            return result
