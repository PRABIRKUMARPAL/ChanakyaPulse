
from typing import Dict, Any
from fastapi import HTTPException
from datetime import datetime

from backend.services.market_data.yahoo_finance_provider import (
    MarketDataError,
    YahooFinanceProvider,
)


market_data_provider = YahooFinanceProvider()


class StockService:
    """Compatibility adapters over the single normalized market-data provider."""

    @staticmethod
    def get_market_quote(symbol: str) -> Dict[str, Any]:
        normalized_symbol = symbol.strip().upper()
        try:
            quote = market_data_provider.get_quote(normalized_symbol)
            return {**quote, "status": "success"}
        except Exception as error:
            return {
                "symbol": normalized_symbol,
                "error": f"Could not fetch data for {normalized_symbol}",
                "details": str(error),
                "timestamp": datetime.now().isoformat(),
                "status": "error",
            }

    @staticmethod
    def get_stock_data(symbol: str) -> Dict[str, Any]:
        """Return the legacy portfolio-service quote shape."""
        symbol = symbol.strip().upper()
        if not symbol:
            raise HTTPException(status_code=400, detail="Stock symbol is required")
        try:
            quote = market_data_provider.get_quote(symbol)
            return {
                "symbol": quote["symbol"],
                "name": quote["name"],
                "price": round(quote["current_price"], 2),
                "change": round(quote["change"], 2),
                "change_percent": round(quote["change_percent"], 2),
                "volume": quote["volume"],
                "market_cap": quote["market_cap"],
                "currency": quote["currency"],
                "last_updated": quote["timestamp"],
            }
        except MarketDataError as error:
            message = str(error).lower()
            status_code = (
                404
                if "not found" in message or "no market data found" in message
                else 503
            )
            raise HTTPException(status_code=status_code, detail=str(error)) from error
        except Exception as error:
            raise HTTPException(
                status_code=503,
                detail="Stock market data provider is temporarily unavailable",
            ) from error

    @staticmethod
    def get_market_history(symbol: str, period: str = "1mo") -> Dict[str, Any]:
        normalized_symbol = symbol.strip().upper()
        try:
            history_data = market_data_provider.get_history(normalized_symbol, period)
            if not history_data:
                return {
                    "symbol": normalized_symbol,
                    "period": period,
                    "error": f"No historical data found for {normalized_symbol}",
                    "timestamp": datetime.now().isoformat(),
                    "status": "error",
                }
            return {
                "symbol": normalized_symbol,
                "period": period,
                "data_points": len(history_data),
                "data": history_data,
                "timestamp": datetime.now().isoformat(),
                "status": "success",
            }
        except Exception as error:
            return {
                "symbol": normalized_symbol,
                "period": period,
                "error": f"Error fetching history for {normalized_symbol}",
                "details": str(error),
                "timestamp": datetime.now().isoformat(),
                "status": "error",
            }

    @staticmethod
    def get_stock_history(symbol: str, period: str = "1mo") -> list:
        symbol = symbol.strip().upper()
        try:
            return market_data_provider.get_history(symbol, period)
        except Exception as error:
            raise HTTPException(
                status_code=503,
                detail="Unable to retrieve historical stock data"
            ) from error

    @staticmethod
    def search_stocks(query: str) -> list:
        query = query.strip()

        if not query:
            raise HTTPException(
                status_code=400,
                detail="Search query is required"
            )

        try:
            return [
                {key: stock[key] for key in ("symbol", "name", "exchange")}
                for stock in market_data_provider.search(query)
            ]
        except Exception as error:
            raise HTTPException(
                status_code=503,
                detail="Stock search provider is temporarily unavailable",
            ) from error

    @staticmethod
    def search_market_stocks(query: str) -> list:
        try:
            return [
                {**stock, "match_type": "yahoo_search"}
                for stock in market_data_provider.search(query)
            ]
        except Exception as error:
            raise HTTPException(
                status_code=502,
                detail=f"Stock search provider error: {str(error)}",
            ) from error
