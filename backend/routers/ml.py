from fastapi import APIRouter, Depends, HTTPException
import httpx
import logging
import os
from typing import List

from backend.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ml", tags=["machine-learning"])
ML_SERVICE_URL = os.getenv("ML_SERVICE_URL", "http://127.0.0.1:8001")


async def get_ml_client():
    async with httpx.AsyncClient(base_url=ML_SERVICE_URL, timeout=120.0) as client:
        yield client


@router.post("/correlation/find")
async def find_correlations(symbols: List[str], period: str = "1y", client: httpx.AsyncClient = Depends(get_ml_client)):
    try:
        response = await client.post("/api/correlation/find", json={"symbols": symbols, "period": period})
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=exc.response.text) from exc
    except httpx.HTTPError as exc:
        logger.exception("ML service connection failed")
        raise HTTPException(status_code=502, detail="ML service unavailable") from exc


@router.get("/correlation/matrix")
async def get_correlation_matrix(symbols: List[str], period: str = "1y", client: httpx.AsyncClient = Depends(get_ml_client)):
    try:
        response = await client.get("/api/correlation/matrix", params={"symbols": symbols, "period": period})
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=exc.response.text) from exc
    except httpx.HTTPError as exc:
        logger.exception("ML service connection failed")
        raise HTTPException(status_code=502, detail="ML service unavailable") from exc


@router.post("/earnings/summarize")
async def summarize_earnings(transcript_text: str, client: httpx.AsyncClient = Depends(get_ml_client)):
    try:
        response = await client.post("/api/earnings/summarize", json={"transcript_text": transcript_text})
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=exc.response.text) from exc
    except httpx.HTTPError as exc:
        logger.exception("ML service connection failed")
        raise HTTPException(status_code=502, detail="ML service unavailable") from exc


@router.post("/sentiment/news")
async def analyze_news_sentiment(news_text: str, client: httpx.AsyncClient = Depends(get_ml_client)):
    try:
        response = await client.post("/api/sentiment/news", json={"news_text": news_text})
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=exc.response.text) from exc
    except httpx.HTTPError as exc:
        logger.exception("ML service connection failed")
        raise HTTPException(status_code=502, detail="ML service unavailable") from exc


@router.post("/predict/forecast")
async def forecast_stock(symbol: str, days: int = 30, client: httpx.AsyncClient = Depends(get_ml_client)):
    try:
        response = await client.post("/api/predict/forecast", json={"symbol": symbol, "days": days})
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=exc.response.text) from exc
    except httpx.HTTPError as exc:
        logger.exception("ML service connection failed")
        raise HTTPException(status_code=502, detail="ML service unavailable") from exc


@router.post("/predict/monte-carlo")
async def monte_carlo_simulation(symbol: str, simulations: int = 1000, days: int = 252, client: httpx.AsyncClient = Depends(get_ml_client)):
    try:
        response = await client.post("/api/predict/monte-carlo", json={"symbol": symbol, "simulations": simulations, "days": days})
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=exc.response.text) from exc
    except httpx.HTTPError as exc:
        logger.exception("ML service connection failed")
        raise HTTPException(status_code=502, detail="ML service unavailable") from exc


@router.get("/health")
async def ml_health_check(client: httpx.AsyncClient = Depends(get_ml_client)):
    try:
        response = await client.get("/health")
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="ML service unavailable") from exc
