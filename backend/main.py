from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Prometheus Instrumentator
from prometheus_fastapi_instrumentator import Instrumentator

# Import routers - fix the import paths

# --- Database init ---
# Routers
from backend.routers import stocks, auth, portfolio,ml

# Database
from backend.core.database import engine, Base

# Import models so SQLAlchemy registers tables
from backend.models import User, Portfolio, Transaction

# Settings
from backend.config.settings import settings
# --- App setup ---
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Advanced Stock Analysis Platform",
    docs_url="/docs",
    redoc_url="/redoc"
)
# --- Database init ---
# In production the schema comes only from Alembic migrations.
if settings.ENVIRONMENT.lower() != "production":
    Base.metadata.create_all(bind=engine)

# --- CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Prometheus metrics ---
# Default is `/metrics`, but you can change to `/api/v1/metrics` to avoid conflicts
Instrumentator().instrument(app).expose(app, endpoint="/api/v1/metrics")

# --- Routers ---
app.include_router(auth.router, prefix="/api/v1", tags=["authentication"])
app.include_router(stocks.router, prefix="/api/v1", tags=["stocks"])
app.include_router(portfolio.router, prefix="/api/v1", tags=["portfolio"])
app.include_router(ml.router, prefix="/api/v1")
# --- Root and health checks ---
@app.get("/")
async def root():
    return {"message": "Chanakya Pulse API v2", "status": "active"}

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": "2.0.0",
        "features": ["authentication", "stocks", "portfolio", "transactions"]
    }

@app.get("/api/v1/health")
async def api_health_check():
    """Specific endpoint for frontend health checks"""
    return {
        "status": "healthy",
        "service": "Chanakya Pulse Backend",
        "version": "2.0.0"
    }

# --- Run ---
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
