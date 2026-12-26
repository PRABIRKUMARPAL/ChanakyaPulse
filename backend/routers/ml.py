from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Query
from fastapi.responses import JSONResponse
import httpx
import logging
from typing import List, Dict, Any

from backend.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ml", tags=["machine-learning"])

# ML service base URL
ML_SERVICE_URL = settings.ML_SERVICE_URL

async def get_ml_client():
    """Dependency for ML service HTTP client"""
    async with httpx.AsyncClient(base_url=ML_SERVICE_URL, timeout=30.0) as client:
        yield client

@router.post("/correlation/find")
async def find_correlations(
    symbols: List[str],
    period: str = "1y",
    client: httpx.AsyncClient = Depends(get_ml_client)
):
    """Find correlated stocks"""
    try:
        response = await client.post("/api/correlation/find", json=symbols, params={
            "period": period
        })
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        logger.error(f"ML service error: {e}")
        raise HTTPException(status_code=502, detail="ML service unavailable")
    except Exception as e:
        logger.error(f"Error in correlation finding: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/correlation/matrix")
async def get_correlation_matrix(
    symbols: List[str] = Query(...),
    period: str = "1y",
    client: httpx.AsyncClient = Depends(get_ml_client)
):
    """Get correlation matrix"""
    try:
        response = await client.get(
            f"/api/correlation/matrix",
            params={"symbols": symbols, "period": period}
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        logger.error(f"ML service error: {e}")
        raise HTTPException(status_code=502, detail="ML service unavailable")
    except Exception as e:
        logger.error(f"Error getting correlation matrix: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/earnings/summarize")
async def summarize_earnings(
    transcript_text: str,
    background_tasks: BackgroundTasks,
    client: httpx.AsyncClient = Depends(get_ml_client)
):
    """Summarize earnings call transcript"""
    try:
        response = await client.post("/api/earnings/summarize", params={
            "transcript_text": transcript_text
        })
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        logger.error(f"ML service error: {e}")
        raise HTTPException(status_code=502, detail="ML service unavailable")
    except Exception as e:
        logger.error(f"Error summarizing earnings: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/sentiment/news")
async def analyze_news_sentiment(
    news_text: str,
    client: httpx.AsyncClient = Depends(get_ml_client)
):
    """Analyze news sentiment"""
    try:
        response = await client.post("/api/sentiment/news", params={
            "news_text": news_text
        })
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        logger.error(f"ML service error: {e}")
        raise HTTPException(status_code=502, detail="ML service unavailable")
    except Exception as e:
        logger.error(f"Error analyzing sentiment: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/predict/forecast")
async def forecast_stock(
    symbol: str,
    days: int = 30,
    client: httpx.AsyncClient = Depends(get_ml_client)
):
    """Forecast stock price"""
    try:
        response = await client.post("/api/predict/forecast", params={
            "symbol": symbol,
            "days": days
        })
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        logger.error(f"ML service error: {e}")
        raise HTTPException(status_code=502, detail="ML service unavailable")
    except Exception as e:
        logger.error(f"Error forecasting stock: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/predict/monte-carlo")
async def monte_carlo_simulation(
    symbol: str,
    simulations: int = 1000,
    days: int = 252,
    client: httpx.AsyncClient = Depends(get_ml_client)
):
    """Run Monte Carlo simulation"""
    try:
        response = await client.post("/api/predict/monte-carlo", params={
            "symbol": symbol,
            "simulations": simulations,
            "days": days
        })
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        logger.error(f"ML service error: {e}")
        raise HTTPException(status_code=502, detail="ML service unavailable")
    except Exception as e:
        logger.error(f"Error in Monte Carlo simulation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def ml_health_check(client: httpx.AsyncClient = Depends(get_ml_client)):
    """Check ML service health"""
    try:
        response = await client.get("/health")
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="ML service unavailable")