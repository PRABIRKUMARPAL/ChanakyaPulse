import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)


class StockPredictor:
    """Historical-return baseline and Monte Carlo risk simulator.

    Outputs are statistical scenarios, not guaranteed price predictions.
    """

    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client

    async def get_historical_data(self, symbol: str, period: str = "2y") -> pd.DataFrame:
        normalized = symbol.strip().upper()
        if not normalized:
            raise ValueError("A valid stock symbol is required")
        loop = asyncio.get_running_loop()
        stock = await loop.run_in_executor(None, yf.Ticker, normalized)
        history = await loop.run_in_executor(None, lambda: stock.history(period=period))
        if history is None or history.empty or "Close" not in history:
            raise ValueError(f"No historical price data found for {normalized}")
        return history

    @staticmethod
    def _valid_closes(closes: np.ndarray) -> np.ndarray:
        values = np.asarray(closes, dtype=float)
        return values[np.isfinite(values) & (values > 0)]

    @classmethod
    def _daily_log_returns(cls, closes: np.ndarray) -> np.ndarray:
        values = cls._valid_closes(closes)
        if values.size < 51:
            raise ValueError("At least 51 valid daily closing prices are required")
        returns = np.diff(np.log(values))
        if not np.all(np.isfinite(returns)) or returns.size < 50:
            raise ValueError("Insufficient valid return observations")
        return returns

    async def forecast(self, symbol: str, days: int = 30) -> Dict[str, Any]:
        if not 1 <= days <= 365:
            raise ValueError("days must be between 1 and 365")
        history = await self.get_historical_data(symbol, "2y")
        closes = self._valid_closes(history["Close"].dropna().to_numpy(dtype=float))
        returns = self._daily_log_returns(closes)
        last_price = float(closes[-1])
        recent = returns[-60:]
        drift = float(np.mean(recent))
        volatility = float(np.std(recent, ddof=1))
        rng = np.random.default_rng()
        shocks = rng.normal(loc=drift, scale=volatility, size=(1000, days))
        paths = last_price * np.exp(np.cumsum(shocks, axis=1))
        mean_path = np.mean(paths, axis=0)
        result = {
            "symbol": symbol.strip().upper(),
            "current_price": last_price,
            "forecast_days": days,
            "forecast_mean": mean_path.tolist(),
            "confidence_intervals": {
                "lower_95": np.percentile(paths, 2.5, axis=0).tolist(),
                "upper_95": np.percentile(paths, 97.5, axis=0).tolist(),
                "lower_68": np.percentile(paths, 16, axis=0).tolist(),
                "upper_68": np.percentile(paths, 84, axis=0).tolist(),
            },
            "daily_log_return_drift": drift,
            "daily_log_return_volatility": volatility,
            "trend": "bullish" if drift > 0 else "bearish" if drift < 0 else "neutral",
            "forecast_date": datetime.now(timezone.utc).isoformat(),
            "model": "historical_log_return_monte_carlo_baseline",
            "disclaimer": "Scenario analysis only; not investment advice or a guaranteed forecast.",
        }
        self.mlflow_client.log_metric("forecast_daily_volatility", volatility)
        self.mlflow_client.log_metric("forecast_daily_drift", drift)
        self.mlflow_client.log_param("forecast_days", days)
        return result

    async def monte_carlo_simulation(
        self, symbol: str, simulations: int = 1000, days: int = 252
    ) -> Dict[str, Any]:
        if not 100 <= simulations <= 20_000:
            raise ValueError("simulations must be between 100 and 20000")
        if not 1 <= days <= 1_000:
            raise ValueError("days must be between 1 and 1000")
        history = await self.get_historical_data(symbol, "5y")
        closes = self._valid_closes(history["Close"].dropna().to_numpy(dtype=float))
        returns = self._daily_log_returns(closes)
        last_price = float(closes[-1])
        mu = float(np.mean(returns))
        sigma = float(np.std(returns, ddof=1))
        rng = np.random.default_rng()
        shocks = rng.normal(
            loc=mu - 0.5 * sigma**2, scale=sigma, size=(simulations, days)
        )
        paths = last_price * np.exp(np.cumsum(shocks, axis=1))
        final_prices = paths[:, -1]
        expected_price = float(np.mean(final_prices))
        terminal_p05 = float(np.percentile(final_prices, 5))
        terminal_p01 = float(np.percentile(final_prices, 1))

        paths_with_initial = np.column_stack(
            [np.full(simulations, last_price), paths]
        )
        running_peaks = np.maximum.accumulate(paths_with_initial, axis=1)
        drawdowns = paths_with_initial / running_peaks - 1.0
        worst_drawdown = float(np.min(drawdowns))

        result = {
            "symbol": symbol.strip().upper(),
            "current_price": last_price,
            "simulations": simulations,
            "time_horizon_days": days,
            "expected_price": expected_price,
            "expected_return": float(expected_price / last_price - 1),
            "value_at_risk_95": terminal_p05,
            "value_at_risk_99": terminal_p01,
            "terminal_price_percentile_05": terminal_p05,
            "terminal_price_percentile_01": terminal_p01,
            "probabilities": {
                "profit": float(np.mean(final_prices > last_price)),
                "20_percent_gain": float(np.mean(final_prices > last_price * 1.2)),
                "20_percent_loss": float(np.mean(final_prices < last_price * 0.8)),
            },
            "risk_metrics": {
                "daily_volatility": sigma,
                "annualized_volatility": float(sigma * np.sqrt(252)),
                "annualized_sharpe_ratio": float(mu / sigma * np.sqrt(252)) if sigma else 0.0,
                "worst_simulated_terminal_return": float(np.min(final_prices / last_price - 1)),
                "worst_simulated_max_drawdown": worst_drawdown,
            },
            "simulation_date": datetime.now(timezone.utc).isoformat(),
            "model": "historical_log_return_monte_carlo",
            "disclaimer": "Simulated scenarios based on historical returns; not a prediction or investment recommendation.",
        }
        self.mlflow_client.log_metric("mc_expected_return", result["expected_return"])
        self.mlflow_client.log_metric("mc_terminal_price_p05", terminal_p05)
        self.mlflow_client.log_metric("mc_worst_drawdown", worst_drawdown)
        return result
