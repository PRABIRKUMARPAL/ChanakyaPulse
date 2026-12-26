from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
import secrets
import os
from typing import List, Optional
import logging
import redis.asyncio as aioredis
# Redis client
redis_client = aioredis.from_url(
    "redis://localhost:6379", decode_responses=True
)

logger = logging.getLogger(__name__)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

def setup_security_middleware(app: FastAPI):
    """Setup all security middleware"""
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv("CORS_ORIGINS", "").split(","),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining"]
    )
    
    # Trusted hosts
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["stockanalyzer.com", "api.stockanalyzer.com", "localhost"]
    )
    
    # GZip compression
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    
    # Rate limiting
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

class SecurityHeadersMiddleware:
    """Custom security headers middleware"""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            async def send_with_headers(message):
                if message["type"] == "http.response.start":
                    headers = dict(message.get("headers", []))
                    # Security headers
                    headers[b"x-frame-options"] = b"DENY"
                    headers[b"x-content-type-options"] = b"nosniff"
                    headers[b"x-xss-protection"] = b"1; mode=block"
                    headers[b"strict-transport-security"] = b"max-age=31536000; includeSubDomains"
                    headers[b"referrer-policy"] = b"strict-origin-when-cross-origin"
                    headers[b"content-security-policy"] = b"default-src 'self'; script-src 'self' 'unsafe-inline'"
                    
                    message["headers"] = [(k, v) for k, v in headers.items()]
                
                await send(message)
            
            await self.app(scope, receive, send_with_headers)
        else:
            await self.app(scope, receive, send)

class APIKeyAuth:
    """API Key authentication for internal services"""
    
    def __init__(self):
        self.api_keys = os.getenv("INTERNAL_API_KEYS", "").split(",")
    
    async def __call__(self, api_key: str = Depends(HTTPBearer())):
        if api_key.credentials not in self.api_keys:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key"
            )
        return api_key.credentials

def validate_input_data(data: dict) -> bool:
    """Validate and sanitize input data"""
    # Prevent NoSQL injection
    forbidden_patterns = ["$where", "$regex", "$ne", "$gt", "$lt"]
    
    def check_value(value):
        if isinstance(value, str):
            return not any(pattern in value.lower() for pattern in forbidden_patterns)
        elif isinstance(value, dict):
            return all(check_value(v) for v in value.values())
        elif isinstance(value, list):
            return all(check_value(v) for v in value)
        return True
    
    return check_value(data)

async def rate_limit_by_user(
    user_id: str,
    requests_per_minute: int = 60
):
    """User-specific rate limiting"""
    redis_key = f"rate_limit:{user_id}"
    current = await redis_client.incr(redis_key)
    
    if current == 1:
        await redis_client.expire(redis_key, 60)
    
    if current > requests_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded"
        )

class SQLInjectionFilter:
    """SQL injection prevention"""
    
    @staticmethod
    def sanitize_input(input_str: str) -> str:
        """Remove potentially dangerous SQL characters"""
        dangerous_patterns = [
            "--", ";", "\"", "'", "/*", "*/", "@@", "@", 
            "char(", "nchar(", "varchar(", "alter", "create", 
            "drop", "exec", "execute", "insert", "update", 
            "delete", "truncate", "union", "select"
        ]
        
        sanitized = input_str
        for pattern in dangerous_patterns:
            sanitized = sanitized.replace(pattern, "")
        
        return sanitized.strip()