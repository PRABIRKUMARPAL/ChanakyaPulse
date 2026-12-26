from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # ML Service Configuration
    APP_NAME: str = "Stock Analyzer ML Service"
    DEBUG: bool = True
    
    # MLflow Configuration
    MLFLOW_TRACKING_URI: str = "file:./mlruns"
    MLFLOW_EXPERIMENT_NAME: str = "stock-analyzer"
    
    # Model Configuration
    SENTIMENT_MODEL: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"
    SUMMARIZATION_MODEL: str = "facebook/bart-large-cnn"
    PREDICTION_MODEL_PATH: str = "/app/models/lstm_stock_predictor.pt"
    
    # Redis for caching
    REDIS_URL: str = "redis://redis:6379/0"
    
    # Feature Flags
    ENABLE_GPU: bool = False
    MODEL_CACHE_SIZE: int = 5
    
    class Config:
        env_file = ".env"

settings = Settings()