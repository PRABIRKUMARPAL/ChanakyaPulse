from contextlib import asynccontextmanager
import logging
import os

import uvicorn
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from core.config import settings
from core.mlflow_client import MLflowClient
from services.correlation_finder import CorrelationFinder
from services.earnings_summarizer import EarningsSummarizer
from services.news_sentiment import NewsSentimentAnalyzer
from services.pro_predictor import StockPredictor
from services.research_pipeline import ResearchPipeline
from services.sector_market_data import SectorMarketData
from services.market_overview import MarketOverview
from services.regime_validation import walk_forward_regime_report
from services.regime_sensitivity import volatility_threshold_sensitivity
from services.news_intelligence import NewsIntelligence
from services.market_data_quality import market_history_quality
from services.fundamental_data import FundamentalDataService
from agents.research_agents import ChiefIntelligenceAgent

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

correlation_finder = None
earnings_summarizer = None
sentiment_analyzer = None
stock_predictor = None
mlflow_client = None
research_pipeline = None
sector_market_data = None
market_overview = None
news_intelligence = None
chief_intelligence_agent = None
fundamental_data_service = None


class CorrelationRequest(BaseModel):
    symbols: list[str] = Field(min_length=2, max_length=50)
    period: str = "1y"


class EarningsRequest(BaseModel):
    transcript_text: str = Field(min_length=1, max_length=100_000)


class NewsRequest(BaseModel):
    news_text: str = Field(min_length=1, max_length=20_000)


class BatchNewsRequest(BaseModel):
    news_items: list[str] = Field(min_length=1, max_length=100)


class ForecastRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    days: int = Field(default=30, ge=1, le=365)


class MonteCarloRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    simulations: int = Field(default=1000, ge=100, le=20_000)
    days: int = Field(default=252, ge=1, le=1_000)


class ResearchRequest(BaseModel):
    portfolio_symbols: list[str] = Field(default_factory=list, max_length=10)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global correlation_finder, earnings_summarizer, sentiment_analyzer, stock_predictor, mlflow_client, research_pipeline, chief_intelligence_agent, sector_market_data, market_overview, news_intelligence, fundamental_data_service
    mlflow_client = MLflowClient()
    correlation_finder = CorrelationFinder(mlflow_client)
    earnings_summarizer = EarningsSummarizer(mlflow_client)
    sentiment_analyzer = NewsSentimentAnalyzer(mlflow_client)
    stock_predictor = StockPredictor(mlflow_client)
    research_pipeline = ResearchPipeline(stock_predictor, sentiment_analyzer, mlflow_client)
    sector_market_data = SectorMarketData()
    market_overview = MarketOverview(stock_predictor, sector_market_data)
    news_intelligence = NewsIntelligence(sentiment_analyzer)
    chief_intelligence_agent = ChiefIntelligenceAgent()
    fundamental_data_service = FundamentalDataService()
    logger.info("ML service initialized; transformer weights load on first request.")
    yield
    logger.info("ML service stopped.")


app = FastAPI(
    title="ChanakyaPulse ML Service",
    description="Financial sentiment, earnings summarization, correlation and risk simulation.",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000,http://frontend:3000").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
async def health_check():
    initialized = all(x is not None for x in (
        correlation_finder, earnings_summarizer, sentiment_analyzer, stock_predictor
    ))
    return {
        "status": "healthy" if initialized else "starting",
        "models_initialized": initialized,
        "transformer_models_loaded": {
            "sentiment": bool(sentiment_analyzer and sentiment_analyzer.model_loaded),
            "earnings": bool(earnings_summarizer and earnings_summarizer.model_loaded),
        },
    }


@app.post("/api/correlation/find")
async def find_correlations(request: CorrelationRequest):
    try:
        return await correlation_finder.find_related_stocks(request.symbols, request.period)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Correlation analysis failed")
        raise HTTPException(status_code=502, detail="Market data or correlation analysis unavailable") from exc


@app.get("/api/correlation/matrix")
async def get_correlation_matrix(symbols: list[str], period: str = "1y"):
    try:
        return await correlation_finder.get_correlation_matrix(symbols, period)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Correlation matrix failed")
        raise HTTPException(status_code=502, detail="Market data or correlation analysis unavailable") from exc


@app.post("/api/earnings/summarize")
async def summarize_earnings(request: EarningsRequest, background_tasks: BackgroundTasks):
    try:
        result = await earnings_summarizer.summarize_transcript(request.transcript_text)
        background_tasks.add_task(
            mlflow_client.log_prediction,
            "earnings_summarization",
            {"text_length": len(request.transcript_text)},
            {"summary_length": len(result.get("summary", ""))},
        )
        return result
    except Exception as exc:
        logger.exception("Earnings summarization failed")
        raise HTTPException(status_code=502, detail="Earnings summarization unavailable") from exc


@app.post("/api/sentiment/news")
async def analyze_news_sentiment(request: NewsRequest):
    try:
        return await sentiment_analyzer.analyze_sentiment(request.news_text)
    except Exception as exc:
        logger.exception("News sentiment analysis failed")
        raise HTTPException(status_code=502, detail="Sentiment model unavailable") from exc


@app.post("/api/sentiment/batch")
async def analyze_batch_sentiment(request: BatchNewsRequest):
    try:
        return await sentiment_analyzer.analyze_batch_sentiment(request.news_items)
    except Exception as exc:
        logger.exception("Batch sentiment analysis failed")
        raise HTTPException(status_code=502, detail="Batch sentiment analysis unavailable") from exc


@app.post("/api/predict/forecast")
async def forecast_stock(request: ForecastRequest):
    try:
        return await stock_predictor.forecast(request.symbol, request.days)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Stock forecast failed")
        raise HTTPException(status_code=502, detail="Stock forecast unavailable") from exc


@app.post("/api/predict/monte-carlo")
async def monte_carlo_simulation(request: MonteCarloRequest):
    try:
        return await stock_predictor.monte_carlo_simulation(
            request.symbol, request.simulations, request.days
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Monte Carlo simulation failed")
        raise HTTPException(status_code=502, detail="Monte Carlo simulation unavailable") from exc


@app.get("/api/market/overview")
async def get_market_overview():
    try:
        return await market_overview.analyze()
    except Exception as exc:
        logger.exception("Market overview failed")
        raise HTTPException(status_code=502, detail="Market overview unavailable") from exc


@app.get("/api/market/regime-validation")
async def get_regime_validation():
    try:
        history = await stock_predictor.get_historical_data("^NSEI", "2y")
        return {
            "walk_forward": walk_forward_regime_report(
                history, min_history=120, step=5, horizons=(5, 20)
            ),
            "volatility_threshold_sensitivity": volatility_threshold_sensitivity(
                history, thresholds=(0.25, 0.30, 0.35, 0.40, 0.45),
                min_history=120, step=5, baseline_threshold=0.35
            ),
            "market_data_quality": market_history_quality(history, max_staleness_days=7),
        }
    except Exception as exc:
        logger.exception("Market regime validation failed")
        raise HTTPException(status_code=502, detail="Market regime validation unavailable") from exc


@app.get("/api/news/{symbol}")
async def get_news_intelligence(symbol: str, limit: int = 20):
    if limit < 1 or limit > 30:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 30")
    try:
        return await news_intelligence.analyze(symbol, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("News intelligence failed for %s", symbol)
        raise HTTPException(status_code=502, detail="News intelligence unavailable") from exc


@app.get("/api/market/sector-strength")
async def get_sector_strength():
    try:
        return await sector_market_data.analyze()
    except Exception as exc:
        logger.exception("Sector strength analysis failed")
        raise HTTPException(status_code=502, detail="Sector market data unavailable") from exc


@app.post("/api/research/{symbol}")
async def research_stock(symbol: str, request: ResearchRequest):
    try:
        return await research_pipeline.analyze(symbol, request.portfolio_symbols)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Research pipeline failed for %s", symbol)
        raise HTTPException(status_code=502, detail="Stock research pipeline unavailable") from exc


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8001")), reload=settings.DEBUG)

@app.get("/api/fundamentals/{symbol}")
async def get_fundamentals(symbol: str):
    """Return normalized provider fundamentals with explicit coverage metadata."""
    try:
        return await fundamental_data_service.fetch(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Fundamental data retrieval failed for %s", symbol)
        raise HTTPException(status_code=502, detail="Fundamental data unavailable") from exc


@app.post("/api/agents/research/{symbol}")
async def agentic_research_stock(symbol: str, request: ResearchRequest):
    """Run core research and enrich the specialist report with available fundamentals."""
    try:
        research = await research_pipeline.analyze(symbol, request.portfolio_symbols)
        research["fundamentals"] = await fundamental_data_service.fetch(symbol)
        research["agentic_analysis"] = chief_intelligence_agent.analyze(research)
        return research
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Agentic research failed for %s", symbol)
        raise HTTPException(status_code=502, detail="Agentic research unavailable") from exc
