from concurrent.futures import ThreadPoolExecutor
from fastapi import APIRouter, HTTPException, Query
from typing import List, Dict, Any
import yfinance as yf
import logging
from datetime import datetime
import pandas as pd

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/stocks", tags=["stocks"])


class StockService:
    """Service class to handle stock data operations"""

    @staticmethod
    def get_stock_data(symbol: str) -> Dict[str, Any]:
        """Get comprehensive stock information"""
        try:
            stock = yf.Ticker(symbol)
            info = stock.info

            # Get current price data from recent history for more accuracy
            hist = stock.history(period="1d")
            current_price = None

            if not hist.empty:
                current_price = float(hist['Close'].iloc[-1])
            else:
                current_price = info.get("currentPrice")
                if current_price:
                    current_price = float(current_price)

            # Calculate change and change percent
            previous_close = info.get("previousClose")
            change = info.get("regularMarketChange", 0)
            change_percent = info.get("regularMarketChangePercent", 0)

            if current_price and previous_close and (not change or change == 0):
                change = current_price - previous_close
                change_percent = (
                    (change / previous_close) * 100 if previous_close != 0 else 0
                )

            return {
                "symbol": symbol.upper(),
                "name": info.get("longName", "N/A"),
                "current_price": current_price,
                "price": current_price,
                "last_updated": datetime.now().isoformat(),
                "previous_close": float(previous_close) if previous_close else None,
                "change": float(change) if change else 0,
                "change_percent": float(change_percent) if change_percent else 0,
                "volume": info.get("volume"),
                "market_cap": info.get("marketCap"),
                "pe_ratio": info.get("trailingPE"),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "day_high": info.get("dayHigh"),
                "day_low": info.get("dayLow"),
                "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
                "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
                "timestamp": datetime.now().isoformat(),
                "status": "success",
            }

        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {str(e)}")
            return {
                "symbol": symbol.upper(),
                "error": f"Could not fetch data for {symbol}",
                "details": str(e),
                "timestamp": datetime.now().isoformat(),
                "status": "error",
            }

    @staticmethod
    
    def get_stock_history(symbol: str, period: str = "1mo") -> Dict[str, Any]:
        """Get historical stock data with enhanced error handling"""
        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period=period)

            if hist.empty:
                return {
                    "symbol": symbol.upper(),
                    "period": period,
                    "error": f"No historical data found for {symbol}",
                    "timestamp": datetime.now().isoformat(),
                    "status": "error",
                }

            history_data = []

            for date, row in hist.iterrows():
                price_columns = ["Open", "High", "Low", "Close"]

                if any(pd.isna(row[column]) for column in price_columns):
                    continue

                history_data.append({
                    "date": date.strftime("%Y-%m-%d"),
                    "open": round(float(row["Open"]), 2),
                    "high": round(float(row["High"]), 2),
                    "low": round(float(row["Low"]), 2),
                    "close": round(float(row["Close"]), 2),
                    "volume": int(row["Volume"]) if pd.notna(row["Volume"]) else 0,
                })

            return {
                "symbol": symbol.upper(),
                "period": period,
                "data_points": len(history_data),
                "data": history_data,
                "timestamp": datetime.now().isoformat(),
                "status": "success",
            }

        except Exception as e:
            logger.error(f"Error fetching history for {symbol}: {str(e)}")
            return {
                "symbol": symbol.upper(),
                "period": period,
                "error": f"Error fetching history for {symbol}",
                "details": str(e),
                "timestamp": datetime.now().isoformat(),
                "status": "error",
            }

    @staticmethod
    def search_stocks(query: str) -> List[Dict[str, str]]:
        """Search stocks by company name or ticker using Yahoo Finance."""
        try:
            search = yf.Search(query, max_results=10)

            results = []

            for item in search.quotes:
                if item.get("quoteType") != "EQUITY":
                    continue

                symbol = item.get("symbol")
                name = item.get("longname") or item.get("shortname")

                if not symbol or not name:
                    continue

                results.append({
                    "symbol": symbol,
                    "name": name,
                    "exchange": item.get("exchDisp", item.get("exchange", "")),
                    "sector": item.get("sector", ""),
                    "industry": item.get("industry", ""),
                    "match_type": "yahoo_search"
                })

            return results

        except Exception as e:
            logger.exception("Stock search failed for query '%s'", query)
            raise HTTPException(
                status_code=502,
                detail=f"Stock search provider error: {str(e)}"
            )


# ---------------- ROUTES ---------------- #

@router.get("/")
async def list_popular_stocks():
    return {
        "message": "Use /search/{query} to find specific stocks or /{symbol} to get stock data",
        "available_endpoints": [
            "/stocks/search/{query}",
            "/stocks/{symbol}",
            "/stocks/{symbol}/history",
            "/stocks/{symbol}/quote",
            "/stocks/batch/{symbols}",
        ],
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/search/{query}")
async def search_stocks(query: str):
    if len(query) < 1:
        raise HTTPException(status_code=400, detail="Query must be at least 1 character long")
    if len(query) > 50:
        raise HTTPException(status_code=400, detail="Query too long, maximum 50 characters")

    results = StockService.search_stocks(query)
    return {
        "query": query,
        "results": results,
        "count": len(results),
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "stock-api",
        "version": "2.0",
        "timestamp": datetime.now().isoformat(),
        "endpoints": [
            "/stocks/",
            "/stocks/search/{query}",
            "/stocks/{symbol}",
            "/stocks/{symbol}/history",
            "/stocks/{symbol}/quote",
            "/stocks/batch/{symbols}",
            "/stocks/health",
        ],
    }


@router.get("/{symbol}")
async def get_stock(symbol: str):
    if not symbol or len(symbol) > 20:
        raise HTTPException(status_code=400, detail="Invalid stock symbol")

    stock_data = StockService.get_stock_data(symbol)

    if stock_data.get("status") == "error":
        raise HTTPException(
            status_code=404 if "not found" in stock_data.get("error", "").lower() else 400,
            detail=stock_data.get("error", "Unknown error occurred"),
        )

    return stock_data


@router.get("/{symbol}/history")
async def get_stock_history(
    symbol: str,
    period: str = Query("1mo", regex="^(1d|5d|1mo|3mo|6mo|1y|2y|5y|10y|ytd|max)$"),
):
    if not symbol or len(symbol) > 20:
        raise HTTPException(status_code=400, detail="Invalid stock symbol")

    history_data = StockService.get_stock_history(symbol, period)

    if history_data.get("status") == "error":
        raise HTTPException(
            status_code=404 if "not found" in history_data.get("error", "").lower() else 400,
            detail=history_data.get("error", "Unknown error occurred"),
        )

    return history_data


@router.get("/batch/{symbols}")
def get_multiple_stocks(symbols: str):
    if not symbols:
        raise HTTPException(status_code=400, detail="No symbols provided")

    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]

    if len(symbol_list) > 20:
        raise HTTPException(status_code=400, detail="Maximum 20 symbols allowed")
    if len(symbol_list) == 0:
        raise HTTPException(status_code=400, detail="No valid symbols provided")

    successful_results, failed_results = [], []

    # Keep external requests bounded to avoid overwhelming the provider.
    with ThreadPoolExecutor(max_workers=min(5, len(symbol_list))) as executor:
        stock_results = list(
            executor.map(StockService.get_stock_data, symbol_list)
        )

    for symbol, stock_data in zip(symbol_list, stock_results):
        if stock_data.get("status") == "error":
            failed_results.append(
                {
                    "symbol": symbol,
                    "error": stock_data.get("error", "Unknown error"),
                    "details": stock_data.get("details", ""),
                }
            )
        else:
            successful_results.append(stock_data)

    return {
        "requested_symbols": symbol_list,
        "successful_count": len(successful_results),
        "error_count": len(failed_results),
        "stocks": successful_results,
        "errors": failed_results if failed_results else None,
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/{symbol}/quote")
async def get_stock_quote(symbol: str):
    if not symbol or len(symbol) > 20:
        raise HTTPException(status_code=400, detail="Invalid stock symbol")

    full_data = StockService.get_stock_data(symbol)

    if full_data.get("status") == "error":
        raise HTTPException(
            status_code=404 if "not found" in full_data.get("error", "").lower() else 400,
            detail=full_data.get("error", "Unknown error occurred"),
        )

    return {
        "symbol": full_data.get("symbol"),
        "name": full_data.get("name"),
        "current_price": full_data.get("current_price"),
        "change": full_data.get("change"),
        "change_percent": full_data.get("change_percent"),
        "volume": full_data.get("volume"),
        "timestamp": full_data.get("timestamp"),
    }
