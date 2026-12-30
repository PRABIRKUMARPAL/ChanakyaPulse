"""Normalized synchronous market-data access through the existing Yahoo provider."""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Callable, Optional

import pandas as pd
import yfinance as yf


class MarketDataError(RuntimeError):
    """Raised when a provider cannot return usable market data."""


class YahooFinanceProvider:
    def __init__(
        self,
        timeout: float = 10,
        ticker_factory: Optional[Callable[[str], Any]] = None,
        search_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.timeout = timeout
        self._ticker_factory = ticker_factory or yf.Ticker
        self._search_factory = search_factory or yf.Search

    @staticmethod
    def _number(value: Any) -> Optional[float]:
        if value is None:
            return None
        try:
            if pd.isna(value):
                return None
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    def get_quote(self, symbol: str) -> dict[str, Any]:
        normalized_symbol = symbol.strip().upper()
        if not normalized_symbol:
            raise ValueError("A stock symbol is required")

        ticker = self._ticker_factory(normalized_symbol)
        history = ticker.history(period="1d", timeout=self.timeout)
        try:
            info = ticker.get_info() or {}
        except Exception:
            info = {}

        current_price = None
        if not history.empty and "Close" in history.columns:
            current_price = self._number(history["Close"].iloc[-1])
        if current_price is None:
            current_price = self._number(info.get("currentPrice"))
        if current_price is None:
            raise MarketDataError(f"No market data found for {normalized_symbol}")

        previous_close = self._number(info.get("previousClose"))
        change = self._number(info.get("regularMarketChange"))
        change_percent = self._number(info.get("regularMarketChangePercent"))
        if previous_close is None:
            previous_close = None
        if change is None:
            change = current_price - previous_close if previous_close is not None else 0
        if change_percent is None:
            change_percent = (
                change / previous_close * 100
                if previous_close not in (None, 0)
                else 0
            )

        return {
            "symbol": normalized_symbol,
            "name": info.get("longName") or info.get("shortName") or "N/A",
            "current_price": current_price,
            "previous_close": previous_close,
            "change": change,
            "change_percent": change_percent,
            "volume": info.get("volume"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "currency": info.get("currency", "USD"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "day_high": info.get("dayHigh"),
            "day_low": info.get("dayLow"),
            "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
            "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def get_history(self, symbol: str, period: str = "1mo") -> list[dict[str, Any]]:
        normalized_symbol = symbol.strip().upper()
        if not normalized_symbol:
            raise ValueError("A stock symbol is required")

        history = self._ticker_factory(normalized_symbol).history(
            period=period,
            timeout=self.timeout,
        )
        rows: list[dict[str, Any]] = []
        required_columns = ("Open", "High", "Low", "Close")
        if any(column not in history.columns for column in required_columns):
            return rows
        for date, row in history.iterrows():
            prices = {
                key: self._number(row[key])
                for key in ("Open", "High", "Low", "Close")
            }
            if any(value is None for value in prices.values()):
                continue
            volume = self._number(row.get("Volume"))
            rows.append({
                "date": date.strftime("%Y-%m-%d"),
                "open": round(prices["Open"], 2),
                "high": round(prices["High"], 2),
                "low": round(prices["Low"], 2),
                "close": round(prices["Close"], 2),
                "volume": int(volume) if volume is not None else 0,
            })
        return rows

    def search(self, query: str) -> list[dict[str, Any]]:
        term = query.strip()
        if not term:
            raise ValueError("A search query is required")

        results = self._search_factory(
            term,
            max_results=10,
            timeout=self.timeout,
        ).quotes or []
        normalized: list[dict[str, Any]] = []
        for item in results:
            if item.get("quoteType") != "EQUITY":
                continue
            symbol = item.get("symbol")
            name = item.get("longname") or item.get("shortname")
            if not symbol or not name:
                continue
            normalized.append({
                "symbol": symbol.strip().upper(),
                "name": name,
                "exchange": item.get("exchDisp") or item.get("exchange") or "",
                "sector": item.get("sector") or "",
                "industry": item.get("industry") or "",
            })
        return normalized
