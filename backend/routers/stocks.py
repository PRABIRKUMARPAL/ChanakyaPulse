from concurrent.futures import ThreadPoolExecutor
from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool
from typing import Any, Dict, List
from datetime import datetime

from backend.services.stock_service import StockService as MarketDataStockService

router = APIRouter(prefix="/stocks", tags=["stocks"])


class StockService(MarketDataStockService):
    """Compatibility facade for callers that imported the former router service."""

    @staticmethod
    def get_stock_data(symbol: str) -> Dict[str, Any]:
        return MarketDataStockService.get_market_quote(symbol)

    @staticmethod
    def get_stock_history(
        symbol: str,
        period: str = "1mo",
    ) -> Dict[str, Any]:
        return MarketDataStockService.get_market_history(symbol, period)

    @staticmethod
    def search_stocks(query: str) -> List[Dict[str, str]]:
        return MarketDataStockService.search_market_stocks(query)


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

@router.get("/search/{query}")
async def search_stocks(query: str):
    if len(query) < 1:
        raise HTTPException(status_code=400, detail="Query must be at least 1 character long")
    if len(query) > 50:
        raise HTTPException(status_code=400, detail="Query too long, maximum 50 characters")

    results = await run_in_threadpool(MarketDataStockService.search_market_stocks, query)
    return {
        "query": query,
        "results": results,
        "count": len(results),
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/{symbol}")
async def get_stock(symbol: str):
    if not symbol or len(symbol) > 20:
        raise HTTPException(status_code=400, detail="Invalid stock symbol")

    stock_data = await run_in_threadpool(MarketDataStockService.get_market_quote, symbol)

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

    history_data = await run_in_threadpool(
        MarketDataStockService.get_market_history,
        symbol,
        period,
    )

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
            executor.map(MarketDataStockService.get_market_quote, symbol_list)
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

    full_data = await run_in_threadpool(MarketDataStockService.get_market_quote, symbol)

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


