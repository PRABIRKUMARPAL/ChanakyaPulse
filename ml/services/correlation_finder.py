import numpy as np
import pandas as pd
import yfinance as yf
from typing import Dict, List, Any
import asyncio
import aiohttp
from datetime import datetime
import time
import logging

logger = logging.getLogger(__name__)

class CorrelationFinder:
    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client
        self.cache = {}
        self.cache_ttl_seconds = 300

    
    async def get_stock_data(self, symbol: str, period: str = "1y") -> pd.Series:
        """Fetch stock price data asynchronously"""
        try:
            cache_key = f"{symbol}_{period}"
            cached = self.cache.get(cache_key)
            if cached and time.monotonic() - cached["cached_at"] < self.cache_ttl_seconds:
                return cached["data"].copy()
            
            # Run yfinance in thread pool since it's synchronous
            loop = asyncio.get_event_loop()
            stock = await loop.run_in_executor(None, yf.Ticker, symbol)
            hist = await loop.run_in_executor(
                None, 
                lambda: stock.history(period=period)['Close']
            )
            
            if hist is None or hist.empty:
                raise ValueError(f"No closing-price history available for {symbol}")
            hist = pd.to_numeric(hist, errors="coerce").dropna()
            self.cache[cache_key] = {"data": hist.copy(), "cached_at": time.monotonic()}
            return hist
            
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {e}")
            raise
    
    async def find_related_stocks(self, symbols: List[str], period: str = "1y") -> Dict[str, Any]:
        """Find stocks with high correlation to the target symbols"""
        try:
            # Fetch data for all symbols
            tasks = [self.get_stock_data(symbol, period) for symbol in symbols]
            stock_data = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Filter out failed requests
            valid_data = {}
            for symbol, data in zip(symbols, stock_data):
                if not isinstance(data, Exception) and not data.empty:
                    valid_data[symbol] = data
            
            if len(valid_data) < 2:
                return {"error": "Insufficient valid data for correlation analysis"}
            
            # Correlate daily percentage returns, not non-stationary price levels.
            prices = pd.DataFrame(valid_data).sort_index()
            returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)
            returns = returns.dropna(how="any")
            if len(returns) < 30:
                return {"error": "At least 30 aligned daily return observations are required for correlation analysis"}
            correlation_matrix = returns.corr(method="pearson").fillna(0.0)
            
            # Find highly correlated pairs
            highly_correlated = []
            for i, sym1 in enumerate(correlation_matrix.columns):
                for j, sym2 in enumerate(correlation_matrix.columns):
                    if i < j and abs(correlation_matrix.iloc[i, j]) > 0.7:
                        highly_correlated.append({
                            'pair': f"{sym1}-{sym2}",
                            'correlation': float(correlation_matrix.iloc[i, j]),
                            'strength': 'strong' if correlation_matrix.iloc[i, j] > 0 else 'inverse'
                        })
            
            # Log to MLflow
            self.mlflow_client.log_metric("correlation_analysis_symbols", len(valid_data))
            self.mlflow_client.log_metric("high_correlations_found", len(highly_correlated))
            
            return {
                "analyzed_symbols": list(valid_data.keys()),
                "correlation_matrix": correlation_matrix.to_dict(),
                "highly_correlated_pairs": sorted(
                    highly_correlated, 
                    key=lambda x: abs(x['correlation']), 
                    reverse=True
                )[:10],  # Top 10
                "period": period,
                "method": "Pearson correlation of aligned daily percentage returns",
                "observations": int(len(returns)),
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in correlation analysis: {e}")
            raise
    
    async def get_correlation_matrix(self, symbols: List[str], period: str = "1y") -> Dict[str, Any]:
        """Get full correlation matrix for symbols"""
        try:
            result = await self.find_related_stocks(symbols, period)
            return {
                "symbols": symbols,
                "correlation_matrix": result.get("correlation_matrix", {}),
                "analysis_date": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Error generating correlation matrix: {e}")
            raise