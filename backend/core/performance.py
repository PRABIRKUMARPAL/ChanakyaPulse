import asyncio
from functools import wraps
import time
from redis import asyncio as aioredis
from typing import Any, Callable
import logging

logger = logging.getLogger(__name__)

class PerformanceOptimizer:
    """Performance optimization utilities"""
    
    @staticmethod
    async def cache_with_ttl(
        redis_client: aioredis.Redis,
        key: str,
        ttl: int = 300,  # 5 minutes default
        coro_func: Callable = None,
        *args, **kwargs
    ) -> Any:
        """Cache with TTL and async function support"""
        try:
            # Try to get from cache
            cached = await redis_client.get(key)
            if cached:
                return cached
            
            # Execute function if not cached
            if coro_func:
                result = await coro_func(*args, **kwargs)
                # Store in cache
                await redis_client.setex(key, ttl, str(result))
                return result
        
        except Exception as e:
            logger.error(f"Cache error for key {key}: {e}")
            # Fallback to direct execution
            if coro_func:
                return await coro_func(*args, **kwargs)
        
        return None

    @staticmethod
    def background_task(func: Callable) -> Callable:
        """Decorator to run function in background"""
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Run in background without waiting
            asyncio.create_task(func(*args, **kwargs))
        return wrapper

    @staticmethod
    def rate_limit(max_calls: int, time_frame: int = 60) -> Callable:
        """Rate limiting decorator"""
        def decorator(func: Callable) -> Callable:
            calls = []
            
            @wraps(func)
            async def wrapper(*args, **kwargs):
                now = time.time()
                # Remove old calls
                calls[:] = [call for call in calls if now - call < time_frame]
                
                if len(calls) >= max_calls:
                    raise Exception("Rate limit exceeded")
                
                calls.append(now)
                return await func(*args, **kwargs)
            
            return wrapper
        return decorator

class DatabaseOptimizer:
    """Database performance optimization"""
    
    @staticmethod
    async def optimize_queries(session):
        """Optimize database queries"""
        # Set timeout
        await session.execute("SET statement_timeout = 5000")
        
        # Enable query logging for slow queries
        await session.execute("SET log_min_duration_statement = 1000")

    @staticmethod
    def create_indexes():
        """Create performance indexes"""
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_stock_data_symbol_date ON stock_data(symbol, date DESC)",
            "CREATE INDEX IF NOT EXISTS idx_portfolio_user_id ON portfolio(user_id)",
            "CREATE INDEX IF NOT EXISTS idx_watchlist_user_symbol ON watchlist(user_id, symbol)",
            "CREATE INDEX IF NOT EXISTS idx_user_email ON users(email)",
        ]
        return indexes

class MemoryOptimizer:
    """Memory usage optimization"""
    
    @staticmethod
    def optimize_data_structures(data: Any) -> Any:
        """Optimize data structures for memory usage"""
        if isinstance(data, list):
            return [MemoryOptimizer.optimize_data_structures(item) for item in data]
        elif isinstance(data, dict):
            return {k: MemoryOptimizer.optimize_data_structures(v) for k, v in data.items()}
        elif isinstance(data, str) and len(data) > 1000:
            # Truncate very long strings
            return data[:1000] + "..."
        return data

    @staticmethod
    def clear_memory_intensive_cache():
        """Clear memory-intensive cache"""
        import gc
        gc.collect()

# Async connection pooling
class ConnectionPool:
    """Manage database connection pooling"""
    
    def __init__(self, max_connections: int = 20):
        self.max_connections = max_connections
        self.semaphore = asyncio.Semaphore(max_connections)
    
    async def acquire_connection(self):
        """Acquire a connection from pool"""
        await self.semaphore.acquire()
        # Return connection or create new one
    
    def release_connection(self):
        """Release connection back to pool"""
        self.semaphore.release()