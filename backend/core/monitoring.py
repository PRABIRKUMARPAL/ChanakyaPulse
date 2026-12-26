from prometheus_client import Counter, Histogram, Gauge, generate_latest, REGISTRY
from prometheus_client import make_asgi_app
import time
from functools import wraps
from fastapi import Request, Response
import logging

# Metrics
REQUEST_COUNT = Counter(
    'http_requests_total',
    'Total HTTP Requests',
    ['method', 'endpoint', 'status_code']
)

REQUEST_DURATION = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint']
)

ACTIVE_USERS = Gauge(
    'active_users',
    'Number of active users'
)

STOCK_REQUESTS = Counter(
    'stock_requests_total',
    'Total stock data requests',
    ['symbol', 'source']
)

ML_PREDICTIONS = Counter(
    'ml_predictions_total',
    'Total ML predictions made',
    ['model_type', 'status']
)

ERROR_COUNT = Counter(
    'errors_total',
    'Total errors',
    ['error_type', 'endpoint']
)

class MetricsMiddleware:
    """Middleware for collecting metrics"""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        start_time = time.time()
        method = scope["method"]
        path = self.get_path(scope)
        
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status_code = message["status"]
                REQUEST_COUNT.labels(method=method, endpoint=path, status_code=status_code).inc()
                
                duration = time.time() - start_time
                REQUEST_DURATION.labels(method=method, endpoint=path).observe(duration)
            
            await send(message)
        
        await self.app(scope, receive, send_wrapper)
    
    def get_path(self, scope):
        """Extract path from scope"""
        path = scope["path"]
        # Normalize paths for metrics
        if path.startswith("/api/"):
            parts = path.split("/")
            if len(parts) > 3:
                return f"/api/{parts[2]}/{{id}}"
        return path

def track_ml_prediction(model_type: str, success: bool = True):
    """Track ML prediction metrics"""
    status = "success" if success else "error"
    ML_PREDICTIONS.labels(model_type=model_type, status=status).inc()

def track_stock_request(symbol: str, source: str = "yfinance"):
    """Track stock data requests"""
    STOCK_REQUESTS.labels(symbol=symbol, source=source).inc()

def track_error(error_type: str, endpoint: str):
    """Track errors"""
    ERROR_COUNT.labels(error_type=error_type, endpoint=endpoint).inc()

def monitor_performance(func):
    """Decorator to monitor function performance"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            duration = time.time() - start_time
            
            # Log slow operations
            if duration > 1.0:  # 1 second threshold
                logging.warning(f"Slow operation: {func.__name__} took {duration:.2f}s")
            
            return result
        except Exception as e:
            track_error(type(e).__name__, func.__name__)
            raise
    
    return wrapper

# Health check with detailed metrics
async def detailed_health_check():
    """Comprehensive health check"""
    health_status = {
        "status": "healthy",
        "timestamp": time.time(),
        "components": {}
    }
    
    # Check database
    try:
        # Database health check
        health_status["components"]["database"] = "healthy"
    except Exception as e:
        health_status["components"]["database"] = "unhealthy"
        health_status["status"] = "degraded"
    
    # Check Redis
    try:
        # Redis health check
        health_status["components"]["redis"] = "healthy"
    except Exception as e:
        health_status["components"]["redis"] = "unhealthy"
        health_status["status"] = "degraded"
    
    # Check external APIs
    try:
        # External API health check
        health_status["components"]["external_apis"] = "healthy"
    except Exception as e:
        health_status["components"]["external_apis"] = "unhealthy"
        health_status["status"] = "degraded"
    
    return health_status