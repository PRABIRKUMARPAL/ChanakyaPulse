from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn
import os
from dotenv import load_dotenv

from services.correlation_finder import CorrelationFinder
from services.earnings_summarizer import EarningsSummarizer
from services.news_sentiment import NewsSentimentAnalyzer
from services.pro_predictor import StockPredictor
from core.config import settings
from core.mlflow_client import MLflowClient
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

# ML model instances (loaded at startup)
correlation_finder = None
earnings_summarizer = None
sentiment_analyzer = None
stock_predictor = None
mlflow_client = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Load ML models
    global correlation_finder, earnings_summarizer, sentiment_analyzer, stock_predictor, mlflow_client
    
    logger.info("Loading ML models...")
    
    try:
        mlflow_client = MLflowClient()
        
        # Initialize models
        correlation_finder = CorrelationFinder(mlflow_client)
        earnings_summarizer = EarningsSummarizer(mlflow_client)
        sentiment_analyzer = NewsSentimentAnalyzer(mlflow_client)
        stock_predictor = StockPredictor(mlflow_client)
        
        logger.info("All ML models loaded successfully!")
        
    except Exception as e:
        logger.error(f"Error loading ML models: {e}")
        raise
    
    yield
    
    # Shutdown: Cleanup resources
    logger.info("Shutting down ML service...")

app = FastAPI(
    title="Stock Analyzer ML Service",
    description="Machine Learning microservice for stock predictions and analysis",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://frontend:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoint
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "models_loaded": all([
            correlation_finder is not None,
            earnings_summarizer is not None,
            sentiment_analyzer is not None,
            stock_predictor is not None
        ])
    }

# Correlation endpoints
@app.post("/api/correlation/find")
async def find_correlations(symbols: list[str], period: str = "1y"):
    try:
        result = await correlation_finder.find_related_stocks(symbols, period)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/correlation/matrix")
async def get_correlation_matrix(symbols: list[str] = Query(...), period: str = "1y"):
    try:
        result = await correlation_finder.get_correlation_matrix(symbols, period)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Earnings summarization endpoints
@app.post("/api/earnings/summarize")
async def summarize_earnings(transcript_text: str, background_tasks: BackgroundTasks):
    try:
        result = await earnings_summarizer.summarize_transcript(transcript_text)
        
        # Log the analysis in background
        background_tasks.add_task(
            mlflow_client.log_prediction,
            "earnings_summarization",
            {"text_length": len(transcript_text)},
            {"summary_length": len(result.get('summary', ''))}
        )
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# News sentiment endpoints
@app.post("/api/sentiment/news")
async def analyze_news_sentiment(news_text: str):
    try:
        result = await sentiment_analyzer.analyze_sentiment(news_text)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/sentiment/batch")
async def analyze_batch_sentiment(news_items: list[str]):
    try:
        results = await sentiment_analyzer.analyze_batch_sentiment(news_items)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Stock prediction endpoints
@app.post("/api/predict/forecast")
async def forecast_stock(symbol: str, days: int = 30):
    try:
        result = await stock_predictor.forecast(symbol, days)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/predict/monte-carlo")
async def monte_carlo_simulation(symbol: str, simulations: int = 1000, days: int = 252):
    try:
        result = await stock_predictor.monte_carlo_simulation(symbol, simulations, days)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,
        reload=settings.DEBUG
    )