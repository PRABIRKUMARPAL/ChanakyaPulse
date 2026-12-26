
import yfinance as yf
import pandas as pd
from typing import Dict, Any
from fastapi import HTTPException
from datetime import datetime, timezone


class StockService:

    @staticmethod
    def get_stock_data(symbol: str) -> Dict[str, Any]:
        symbol = symbol.strip().upper()

        if not symbol:
            raise HTTPException(status_code=400, detail="Stock symbol is required")

        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period="1d")

            if hist.empty or pd.isna(hist["Close"].iloc[-1]):
                raise HTTPException(
                    status_code=404,
                    detail=f"No market data found for {symbol}"
                )

            current_price = float(hist["Close"].iloc[-1])

            try:
                info = stock.info or {}
            except Exception:
                info = {}

            previous_close = info.get("previousClose", current_price)

            if pd.isna(previous_close) or previous_close <= 0:
                previous_close = current_price

            change = current_price - previous_close
            change_percent = (
                (change / previous_close) * 100
                if previous_close else 0
            )

            return {
                "symbol": symbol,
                "name": info.get("longName", info.get("shortName", "")),
                "price": round(current_price, 2),
                "change": round(change, 2),
                "change_percent": round(change_percent, 2),
                "volume": info.get("volume"),
                "market_cap": info.get("marketCap"),
                "currency": info.get("currency", "USD"),
                "last_updated": datetime.now(timezone.utc).isoformat()
            }

        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Stock market data provider is temporarily unavailable"
            )

    @staticmethod
    def get_stock_history(symbol: str, period: str = "1mo") -> list:
        symbol = symbol.strip().upper()

        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period=period)

            if hist.empty:
                return []

            history_data = []

            for date, row in hist.iterrows():

                required_values = [
                    row["Open"],
                    row["High"],
                    row["Low"],
                    row["Close"]
                ]

                if any(pd.isna(value) for value in required_values):
                    continue

                history_data.append({
                    "date": pd.Timestamp(date).strftime("%Y-%m-%d"),
                    "open": round(float(row["Open"]), 2),
                    "high": round(float(row["High"]), 2),
                    "low": round(float(row["Low"]), 2),
                    "close": round(float(row["Close"]), 2),
                    "volume": (
                        int(row["Volume"])
                        if pd.notna(row["Volume"]) else 0
                    )
                })

            return history_data

        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Unable to retrieve historical stock data"
            )

    @staticmethod
    def search_stocks(query: str) -> list:
        query = query.strip()

        if not query:
            raise HTTPException(
                status_code=400,
                detail="Search query is required"
            )

        try:
            search = yf.Search(query, max_results=10)
            quotes = search.quotes or []

            results = []

            for stock in quotes:
                if stock.get("quoteType") != "EQUITY":
                    continue

                results.append({
                    "symbol": stock.get("symbol", "").upper(),
                    "name": stock.get(
                        "longname",
                        stock.get("shortname", "")
                    ),
                    "exchange": stock.get(
                        "exchDisp",
                        stock.get("exchange", "")
                    )
                })

            return results

        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Stock search provider is temporarily unavailable"
            )
