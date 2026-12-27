import os
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from backend.routers import auth, ml, portfolio, stocks
from backend.core.database import Base, engine
from backend.models import Portfolio, Transaction, User  # noqa: F401
from backend.config.settings import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Advanced Stock Analysis Platform",
    docs_url="/docs" if settings.ENVIRONMENT.lower() != "production" else None,
    redoc_url="/redoc" if settings.ENVIRONMENT.lower() != "production" else None,
)

# Development convenience only. Production schema changes are applied with Alembic.
if settings.ENVIRONMENT.lower() != "production":
    Base.metadata.create_all(bind=engine)

origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    # Permit this project's Vercel production and preview deployment domains.
    # This avoids stale deployment-specific origins breaking browser preflight requests.
    allow_origin_regex=r"https://chanakya-pulse(?:-[a-z0-9-]+)?\\.vercel\\.app",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if settings.ENVIRONMENT.lower() == "production":
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )
    return response

Instrumentator().instrument(app).expose(app, endpoint="/api/v1/metrics")

app.include_router(auth.router, prefix="/api/v1", tags=["authentication"])
app.include_router(stocks.router, prefix="/api/v1", tags=["stocks"])
app.include_router(portfolio.router, prefix="/api/v1", tags=["portfolio"])
app.include_router(ml.router, prefix="/api/v1")

@app.get("/")
async def root():
    return {"message": "Chanakya Pulse API v2", "status": "active"}

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "features": ["authentication", "stocks", "portfolio", "transactions"],
    }

@app.get("/api/v1/health")
async def api_health_check():
    return {
        "status": "healthy",
        "service": "Chanakya Pulse Backend",
        "version": settings.VERSION,
    }

if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=settings.ENVIRONMENT.lower() == "development",
    )
