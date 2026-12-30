from fastapi import APIRouter, Depends, HTTPException
import httpx
import logging
from pydantic import BaseModel, Field

from backend.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ml", tags=["machine-learning"])


class CorrelationRequest(BaseModel):
    symbols: list[str] = Field(min_length=2, max_length=50)
    period: str = Field(default="1y", min_length=1, max_length=20)


class EarningsRequest(BaseModel):
    transcript_text: str = Field(min_length=1, max_length=100_000)


class NewsRequest(BaseModel):
    news_text: str = Field(min_length=1, max_length=20_000)


class ResearchRequest(BaseModel):
    portfolio_symbols: list[str] = Field(default_factory=list, max_length=10)


async def get_ml_client():
    async with httpx.AsyncClient(
        base_url=settings.ML_SERVICE_URL.rstrip("/"),
        timeout=httpx.Timeout(120.0, connect=5.0),
    ) as client:
        yield client


async def _forward(client: httpx.AsyncClient, method: str, path: str, **kwargs):
    try:
        response = await client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        # Do not expose arbitrary upstream response bodies to API consumers.
        status_code = exc.response.status_code
        if 400 <= status_code < 500:
            logger.info("ML service rejected request with HTTP %s for %s", status_code, path)
            raise HTTPException(
                status_code=status_code,
                detail="ML service rejected the request",
            ) from None
        logger.warning("ML service returned HTTP %s for %s", status_code, path)
        raise HTTPException(status_code=502, detail="ML service unavailable") from None
    except httpx.HTTPError:
        logger.exception("ML service connection failed for %s", path)
        raise HTTPException(status_code=502, detail="ML service unavailable") from None


@router.post("/correlation/find")
async def find_correlations(request: CorrelationRequest, client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "POST", "/api/correlation/find", json=request.model_dump())


@router.get("/correlation/matrix")
async def get_correlation_matrix(symbols: list[str], period: str = "1y", client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "GET", "/api/correlation/matrix", params={"symbols": symbols, "period": period})


@router.post("/earnings/summarize")
async def summarize_earnings(request: EarningsRequest, client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "POST", "/api/earnings/summarize", json=request.model_dump())


@router.post("/sentiment/news")
async def analyze_news_sentiment(request: NewsRequest, client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "POST", "/api/sentiment/news", json=request.model_dump())


@router.post("/predict/forecast")
async def forecast_stock(symbol: str, days: int = 30, client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "POST", "/api/predict/forecast", json={"symbol": symbol, "days": days})


@router.post("/predict/monte-carlo")
async def monte_carlo_simulation(symbol: str, simulations: int = 1000, days: int = 252, client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "POST", "/api/predict/monte-carlo", json={"symbol": symbol, "simulations": simulations, "days": days})


@router.get("/health")
async def ml_health_check(client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "GET", "/health")


@router.post("/research/{symbol}")
async def research_stock(symbol: str, request: ResearchRequest, client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "POST", f"/api/research/{symbol}", json=request.model_dump())


@router.post("/agents/research/{symbol}")
async def agentic_research_stock(symbol: str, request: ResearchRequest, client: httpx.AsyncClient = Depends(get_ml_client)):
    return await _forward(client, "POST", f"/api/agents/research/{symbol}", json=request.model_dump())
