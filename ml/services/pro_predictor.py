import asyncio
import io
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict

import numpy as np
import pandas as pd
import requests
import yfinance as yf

logger = logging.getLogger(__name__)

STOOQ_DAILY_URL = "https://stooq.com/q/d/l/"


class StockPredictor:
    """Historical-return baseline and Monte Carlo risk simulator.

    NSE-listed equities and NIFTY 50 use jugaad-data first, then Yahoo Finance.
    Stooq remains a fallback only for symbols with known Stooq coverage.
    Outputs are statistical scenarios, not guaranteed price predictions.
    """

    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client

    @staticmethod
    def _period_years(period: str) -> int:
        return {"1y": 1, "2y": 2, "5y": 5}.get(period, 2)

    @staticmethod
    def _normalize_nse_frame(raw: Any, symbol: str) -> pd.DataFrame:
        frame = raw.copy() if isinstance(raw, pd.DataFrame) else pd.DataFrame(raw)
        if frame.empty:
            return pd.DataFrame()

        # NSE history endpoints have used slightly different column labels.
        normalized = {str(column).strip().lower().replace("_", " "): column for column in frame.columns}
        date_column = next(
            (normalized[key] for key in ("date", "date1", "date 1", "timestamp", "indexdate", "index date", "historicaldate", "historical date") if key in normalized),
            None,
        )
        close_column = next(
            (normalized[key] for key in ("close", "close price", "closeprice", "closing", "closing price", "index close", "indexclose") if key in normalized),
            None,
        )
        if date_column is None or close_column is None:
            raise ValueError(f"NSE returned an unexpected historical-data format for {symbol}")

        result = pd.DataFrame(index=pd.to_datetime(frame[date_column], errors="coerce"))
        result.index.name = "Date"
        result["Close"] = pd.to_numeric(frame[close_column].to_numpy(), errors="coerce")
        for target, aliases in {
            "Open": ("open", "open price"),
            "High": ("high", "high price"),
            "Low": ("low", "low price"),
            "Volume": ("volume", "total traded quantity", "shares traded"),
        }.items():
            source = next((normalized[key] for key in aliases if key in normalized), None)
            if source is not None:
                result[target] = pd.to_numeric(frame[source].to_numpy(), errors="coerce")

        result = result[~result.index.isna()].dropna(subset=["Close"])
        result = result[result["Close"] > 0].sort_index()
        result.attrs["data_source"] = "nse_jugaad_data"
        return result

    @staticmethod
    def _download_nse_history(symbol: str, period: str) -> pd.DataFrame:
        """Fetch daily history from NSE through the maintained jugaad-data client."""
        from jugaad_data.nse import index_raw, stock_df

        end_date = date.today()
        start_date = end_date - timedelta(days=365 * StockPredictor._period_years(period) + 10)

        if symbol == "^NSEI":
            raw = index_raw("NIFTY 50", start_date, end_date)
        elif symbol.endswith(".NS"):
            raw = stock_df(
                symbol=symbol[:-3],
                from_date=start_date,
                to_date=end_date,
                series="EQ",
            )
        else:
            return pd.DataFrame()

        return StockPredictor._normalize_nse_frame(raw, symbol)

    @staticmethod
    def _normalize_history(raw: Any, symbol: str, source: str) -> pd.DataFrame:
        """Normalize provider output and reject unusable daily closing-price data."""
        if raw is None or not isinstance(raw, (pd.DataFrame, pd.Series)):
            return pd.DataFrame()

        if isinstance(raw, pd.Series):
            frame = raw.rename("Close").to_frame()
        else:
            frame = raw.copy()
            if isinstance(frame.columns, pd.MultiIndex):
                close_column = next(
                    (
                        column for column in frame.columns
                        if any(str(level).strip().lower() == "close" for level in column)
                    ),
                    None,
                )
                if close_column is None:
                    return pd.DataFrame()
                frame = frame.loc[:, [close_column]].copy()
                frame.columns = ["Close"]
            elif "Close" not in frame.columns:
                close_column = next(
                    (column for column in frame.columns if str(column).strip().lower() == "close"),
                    None,
                )
                if close_column is None:
                    return pd.DataFrame()
                frame = frame.rename(columns={close_column: "Close"})

        if "Close" not in frame.columns:
            return pd.DataFrame()

        try:
            frame.index = pd.to_datetime(frame.index, errors="coerce", utc=True).tz_convert(None)
        except (TypeError, ValueError):
            return pd.DataFrame()

        frame.index.name = "Date"
        frame["Close"] = pd.to_numeric(frame["Close"], errors="coerce")
        frame = frame[~frame.index.isna()]
        frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=["Close"])
        frame = frame[frame["Close"] > 0]
        frame = frame[~frame.index.duplicated(keep="last")].sort_index()
        if frame.empty:
            return frame
        frame.attrs["data_source"] = source
        return frame

    @staticmethod
    def _stooq_symbol(symbol: str) -> str:
        normalized = symbol.strip().lower()
        if normalized in {"^nsei", "^nsebank"} or normalized.endswith(".ns"):
            raise ValueError(f"Stooq fallback is not configured for NSE symbol {symbol}")
        if "." not in normalized:
            return f"{normalized}.us"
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
        errors = []

        # Indian equities and their benchmark use NSE first; other markets use Yahoo first.
        providers = (
            ("nse", self._download_nse_history),
            ("yahoo", None),
            ("stooq", self._download_stooq_history),
        ) if normalized.endswith(".NS") or normalized.startswith("^NSE") else (
            ("yahoo", None),
            ("stooq", self._download_stooq_history),
        )

        for provider, downloader in providers:
            try:
                if provider == "yahoo":
                    ticker = await loop.run_in_executor(None, yf.Ticker, normalized)
                    history = await loop.run_in_executor(
                        None, lambda: ticker.history(period=period, auto_adjust=False)
                    )
                    source = "yahoo_finance"
                else:
                    history = await loop.run_in_executor(None, downloader, normalized, period) if provider == "nse" else await loop.run_in_executor(None, downloader, normalized)
                    source = "nse_jugaad_data" if provider == "nse" else "stooq"

                history = self._normalize_history(history, normalized, source)
                if not history.empty:
                    if provider == "stooq":
                        years = self._period_years(period)
                        cutoff = pd.Timestamp.now(tz=None).normalize() - pd.DateOffset(years=years)
                        history = history.loc[history.index >= cutoff]
                    if not history.empty:
                        history.attrs["data_source"] = source
                        return history
                errors.append(f"{provider}: no usable rows")
                logger.warning("%s returned no usable history for %s", provider, normalized)
            except Exception as exc:
                errors.append(f"{provider}: {type(exc).__name__}: {exc}")
                logger.warning("%s history failed for %s: %s", provider, normalized, exc)

        raise ValueError(
            f"Historical market data unavailable for {normalized}. " + " | ".join(errors)
        )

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
