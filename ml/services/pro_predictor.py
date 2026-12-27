import asyncio
import io
import logging
from datetime import datetime, timezone
from typing import Any, Dict

import numpy as np
import pandas as pd
import requests
import yfinance as yf

logger = logging.getLogger(__name__)

STOOQ_DAILY_URL = "https://stooq.com/q/d/l/"


class StockPredictor:
    """Historical-return baseline and Monte Carlo risk simulator.

    Outputs are statistical scenarios, not guaranteed price predictions.
    Yahoo Finance is the primary source; Stooq is a secondary fallback for
    symbols with Stooq coverage (for example, US tickers such as AAPL).
    """

    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client

    @staticmethod
    def _stooq_symbol(symbol: str) -> str:
        normalized = symbol.strip().lower()
        # Stooq uses the .us suffix for US-listed symbols. Do not guess
        # mappings for other exchanges; unsupported symbols fail explicitly.
        if "." not in normalized:
            return f"{normalized}.us"
        if normalized.endswith(".ns"):
            raise ValueError(
                "Stooq fallback is not configured for NSE symbols; "
                "Yahoo Finance data is currently unavailable."
            )
        return normalized

    @staticmethod
    def _download_stooq_history(symbol: str) -> pd.DataFrame:
        stooq_symbol = StockPredictor._stooq_symbol(symbol)
        response = requests.get(
            STOOQ_DAILY_URL,
            params={"s": stooq_symbol, "i": "d"},
            timeout=(5, 20),
            headers={"User-Agent": "ChanakyaPulse/1.0 market-data-client"},
        )
        response.raise_for_status()
        if not response.text.strip():
            return pd.DataFrame()

        frame = pd.read_csv(io.StringIO(response.text))
        if frame.empty or not {"Date", "Close"}.issubset(frame.columns):
            return pd.DataFrame()

        frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
        frame["Close"] = pd.to_numeric(frame["Close"], errors="coerce")
        frame = frame.dropna(subset=["Date", "Close"])
        frame = frame.set_index("Date").sort_index()
        frame.attrs["data_source"] = "stooq"
        return frame

    async def get_historical_data(self, symbol: str, period: str = "2y") -> pd.DataFrame:
        normalized = symbol.strip().upper()
        if not normalized:
            raise ValueError("A valid stock symbol is required")

        loop = asyncio.get_running_loop()
        try:
            stock = await loop.run_in_executor(None, yf.Ticker, normalized)
            history = await loop.run_in_executor(
                None, lambda: stock.history(period=period, auto_adjust=False)
            )
            if history is not None and not history.empty and "Close" in history:
                history.attrs["data_source"] = "yahoo_finance"
                return history
            logger.warning("Yahoo Finance returned no history for %s; trying Stooq", normalized)
        except Exception as exc:
            logger.warning(
                "Yahoo Finance history failed for %s (%s); trying Stooq",
                normalized,
                type(exc).__name__,
            )

        try:
            history = await loop.run_in_executor(
                None, self._download_stooq_history, normalized
            )
        except Exception as exc:
            logger.exception("Stooq fallback failed for %s", normalized)
            raise ValueError(
                f"Historical data unavailable for {normalized}: "
                f"Yahoo Finance returned no usable data and Stooq fallback failed "
                f"({type(exc).__name__})."
            ) from exc

        if history is None or history.empty or "Close" not in history:
            raise ValueError(
                f"No historical price data found for {normalized} from Yahoo Finance "
                "or the configured Stooq fallback."
            )

        # Keep the requested lookback window when Stooq returns its full history.
        years = 5 if period == "5y" else 2
        cutoff = pd.Timestamp.now(tz=None).normalize() - pd.DateOffset(years=years)
        history = history.loc[history.index >= cutoff]
        if history.empty:
            raise ValueError(
                f"Stooq returned no usable prices within the requested {period} "
                f"lookback for {normalized}."
            )
        history.attrs["data_source"] = "stooq"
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
            "data_source": history.attrs.get("data_source", "unknown"),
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
            "data_source": history.attrs.get("data_source", "unknown"),
            "disclaimer": "Simulated scenarios based on historical returns; not a prediction or investment recommendation.",
        }
        self.mlflow_client.log_metric("mc_expected_return", result["expected_return"])
        self.mlflow_client.log_metric("mc_terminal_price_p05", terminal_p05)
        self.mlflow_client.log_metric("mc_worst_drawdown", worst_drawdown)
        return result
