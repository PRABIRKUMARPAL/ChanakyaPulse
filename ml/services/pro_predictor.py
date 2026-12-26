import numpy as np
import pandas as pd
import yfinance as yf
from typing import Dict, List, Any
import asyncio
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class StockPredictor:
    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client
        
    async def get_historical_data(self, symbol: str, period: str = "2y") -> pd.DataFrame:
        """Fetch historical stock data"""
        try:
            loop = asyncio.get_event_loop()
            stock = await loop.run_in_executor(None, yf.Ticker, symbol)
            hist = await loop.run_in_executor(None, lambda: stock.history(period=period))
            return hist
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {e}")
            raise
    
    async def forecast(self, symbol: str, days: int = 30) -> Dict[str, Any]:
        """Simple stock price forecasting using moving averages"""
        try:
            hist_data = await self.get_historical_data(symbol, "2y")
            
            if hist_data.empty:
                return {"error": f"No historical data found for {symbol}"}
            
            closes = hist_data['Close'].values
            
            # Simple forecasting using moving averages
            short_ma = self._moving_average(closes, 20)
            long_ma = self._moving_average(closes, 50)
            
            # Generate forecast (simplified)
            last_price = closes[-1]
            volatility = np.std(closes[-30:]) / last_price  # 30-day volatility
            
            # Simple Monte Carlo forecast
            forecasts = []
            for _ in range(100):  # 100 simulations
                forecast = self._generate_forecast(last_price, volatility, days)
                forecasts.append(forecast)
            
            forecasts = np.array(forecasts)
            forecast_mean = np.mean(forecasts, axis=0)
            forecast_std = np.std(forecasts, axis=0)
            
            confidence_intervals = {
                'upper_95': forecast_mean + 1.96 * forecast_std,
                'lower_95': forecast_mean - 1.96 * forecast_std,
                'upper_68': forecast_mean + forecast_std,
                'lower_68': forecast_mean - forecast_std
            }
            
            result = {
                "symbol": symbol,
                "current_price": float(last_price),
                "forecast_days": days,
                "forecast_mean": forecast_mean.tolist(),
                "confidence_intervals": {k: v.tolist() for k, v in confidence_intervals.items()},
                "volatility": float(volatility),
                "trend": "bullish" if short_ma[-1] > long_ma[-1] else "bearish",
                "forecast_date": datetime.now().isoformat(),
                "model": "monte_carlo_ma"
            }
            
            # Log prediction metrics
            self.mlflow_client.log_metric("forecast_volatility", result["volatility"])
            self.mlflow_client.log_param("forecast_days", days)
            
            return result
            
        except Exception as e:
            logger.error(f"Error in stock forecasting: {e}")
            raise
    
    async def monte_carlo_simulation(self, symbol: str, simulations: int = 1000, days: int = 252) -> Dict[str, Any]:
        """Monte Carlo simulation for stock price paths"""
        try:
            hist_data = await self.get_historical_data(symbol, "5y")
            
            if hist_data.empty:
                return {"error": f"No historical data found for {symbol}"}
            
            closes = hist_data['Close'].values
            returns = np.diff(closes) / closes[:-1]
            
            # Calculate parameters
            mu = np.mean(returns)
            sigma = np.std(returns)
            last_price = closes[-1]
            
            # Run Monte Carlo simulations
            price_paths = []
            final_prices = []
            
            for _ in range(simulations):
                prices = [last_price]
                for _ in range(days):
                    # Geometric Brownian Motion
                    drift = mu - 0.5 * sigma**2
                    shock = sigma * np.random.normal()
                    price = prices[-1] * np.exp(drift + shock)
                    prices.append(price)
                
                price_paths.append(prices)
                final_prices.append(prices[-1])
            
            price_paths = np.array(price_paths)
            final_prices = np.array(final_prices)
            
            # Calculate statistics
            expected_price = np.mean(final_prices)
            value_at_risk_95 = np.percentile(final_prices, 5)
            value_at_risk_99 = np.percentile(final_prices, 1)
            
            # Probability of profit/loss
            prob_profit = np.mean(final_prices > last_price)
            prob_20_percent_gain = np.mean(final_prices > last_price * 1.2)
            prob_20_percent_loss = np.mean(final_prices < last_price * 0.8)
            
            result = {
                "symbol": symbol,
                "current_price": float(last_price),
                "simulations": simulations,
                "time_horizon_days": days,
                "expected_price": float(expected_price),
                "expected_return": float((expected_price - last_price) / last_price),
                "value_at_risk_95": float(value_at_risk_95),
                "value_at_risk_99": float(value_at_risk_99),
                "probabilities": {
                    "profit": float(prob_profit),
                    "20_percent_gain": float(prob_20_percent_gain),
                    "20_percent_loss": float(prob_20_percent_loss)
                },
                "risk_metrics": {
                    "volatility": float(sigma),
                    "sharpe_ratio": float(mu / sigma) if sigma > 0 else 0,
                    "max_drawdown_simulated": float((np.min(price_paths) - last_price) / last_price)
                },
                "simulation_date": datetime.now().isoformat()
            }
            
            # Log simulation metrics
            self.mlflow_client.log_metric("mc_expected_return", result["expected_return"])
            self.mlflow_client.log_metric("mc_var_95", result["value_at_risk_95"])
            
            return result
            
        except Exception as e:
            logger.error(f"Error in Monte Carlo simulation: {e}")
            raise
    
    def _moving_average(self, data: np.ndarray, window: int) -> np.ndarray:
        """Calculate moving average"""
        return np.convolve(data, np.ones(window)/window, mode='valid')
    
    def _generate_forecast(self, start_price: float, volatility: float, days: int) -> np.ndarray:
        """Generate single forecast path"""
        prices = [start_price]
        for _ in range(days):
            # Random walk with drift
            change = np.random.normal(0, volatility)
            new_price = prices[-1] * (1 + change)
            prices.append(max(new_price, 0))  # Price can't be negative
        return np.array(prices[1:])