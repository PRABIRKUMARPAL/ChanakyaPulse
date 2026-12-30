import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from services.market_intelligence import classify_market
from services.market_data_quality import market_history_quality
from services.research_evidence import ResearchEvidenceProvider

logger = logging.getLogger(__name__)


class ResearchPipeline:
    """Explainable, rules-based equity research pipeline.

    This is a transparent research heuristic, not a trained buy/sell model.
    """

    def __init__(self, predictor, sentiment_analyzer, mlflow_client, evidence_provider=None):
        self.predictor = predictor
        self.sentiment = sentiment_analyzer
        self.mlflow = mlflow_client
        self.evidence_provider = evidence_provider or ResearchEvidenceProvider()

    @staticmethod
    def _clean_history(frame: pd.DataFrame, symbol: str) -> pd.DataFrame:
        if frame is None or frame.empty or "Close" not in frame:
            raise ValueError(f"No usable market history available for {symbol}")
        data = frame.copy()
        data = data[~data.index.duplicated(keep="last")].sort_index()
        data["Close"] = pd.to_numeric(data["Close"], errors="coerce")
        data = data.replace([np.inf, -np.inf], np.nan).dropna(subset=["Close"])
        data = data[data["Close"] > 0]
        if len(data) < 60:
            raise ValueError(f"At least 60 valid daily prices are required for {symbol}")
        return data

    @classmethod
    def _validated_history(cls, frame: pd.DataFrame, symbol: str) -> tuple[pd.DataFrame, dict[str, Any]]:
        """Normalize history, then reject it unless the usable series is fresh and clean."""
        raw_quality = market_history_quality(frame, max_staleness_days=7)
        cleaned = cls._clean_history(frame, symbol)
        quality = market_history_quality(cleaned, max_staleness_days=7)
        if not quality.get("available") or not quality.get("fresh") or quality.get("status") != "clean":
            raise ValueError(f"Market data quality gate rejected {symbol}: {quality.get('reason', quality.get('status', 'unknown'))}")
        return cleaned, {
            "raw": raw_quality,
            "validated": quality,
            "normalization_applied": raw_quality.get("status") != "clean",
        }

    @staticmethod
    def _indicators(frame: pd.DataFrame) -> dict[str, float]:
        close = frame["Close"].astype(float)
        returns = close.pct_change().dropna()
        ema20 = close.ewm(span=20, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()
        delta = close.diff()
        # Wilder's RSI uses recursively smoothed average gains/losses.
        period = 14
        gains = delta.clip(lower=0)
        losses = -delta.clip(upper=0)
        avg_gain = gains.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        avg_loss = losses.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        latest_gain = float(avg_gain.iloc[-1])
        latest_loss = float(avg_loss.iloc[-1])
        if latest_loss == 0 and latest_gain == 0:
            rsi = 50.0
        elif latest_loss == 0:
            rsi = 100.0
        elif latest_gain == 0:
            rsi = 0.0
        else:
            rs = latest_gain / latest_loss
            rsi = 100.0 - (100.0 / (1.0 + rs))
        annual_vol = float(returns.tail(60).std(ddof=1) * np.sqrt(252))
        peak = close.cummax()
        drawdown = float((close / peak - 1).iloc[-1])
        return {
            "last_close": float(close.iloc[-1]),
            "return_20d": float(close.pct_change(20).iloc[-1]),
            "return_60d": float(close.pct_change(60).iloc[-1]),
            "ema20": float(ema20.iloc[-1]),
            "ema50": float(ema50.iloc[-1]),
            "rsi14": float(rsi),
            "annualized_volatility": annual_vol,
            "current_drawdown": drawdown,
            "observations": int(len(close)),
        }

    async def _fetch_news(self, symbol: str) -> list[str]:
        loop = asyncio.get_running_loop()
        def fetch():
            try:
                items = yf.Ticker(symbol).news or []
                titles = []
                for item in items[:10]:
                    content = item.get("content") or {}
                    title = content.get("title") or item.get("title")
                    if title:
                        titles.append(str(title)[:1000])
                return titles
            except Exception as exc:
                logger.warning("News retrieval failed for %s: %s", symbol, exc)
                return []
        return await loop.run_in_executor(None, fetch)

    async def analyze(self, symbol: str, portfolio_symbols: list[str] | None = None) -> dict[str, Any]:
        symbol = symbol.strip().upper()
        if not symbol or len(symbol) > 20:
            raise ValueError("A valid ticker symbol is required")

        stock_history, stock_quality = self._validated_history(
            await self.predictor.get_historical_data(symbol, "2y"), symbol
        )
        metrics = self._indicators(stock_history)

        benchmark_symbol = "^NSEI" if symbol.endswith(".NS") else "SPY"
        benchmark_history, benchmark_quality = self._validated_history(
            await self.predictor.get_historical_data(benchmark_symbol, "2y"),
            benchmark_symbol,
        )
        benchmark = self._indicators(benchmark_history)
        try:
            research_evidence = await self.evidence_provider.fetch(symbol)
        except Exception as exc:
            logger.warning("Fundamental and earnings evidence unavailable for %s: %s", symbol, exc)
            unavailable = {
                "status": "unavailable",
                "available": False,
                "source": "Yahoo Finance via yfinance",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "errors": [f"{type(exc).__name__}: {exc}"],
            }
            research_evidence = {"fundamentals": unavailable, "earnings": unavailable}

        if metrics["ema20"] > metrics["ema50"] and metrics["return_20d"] > 0:
            direction = "bullish"
        elif metrics["ema20"] < metrics["ema50"] and metrics["return_20d"] < 0:
            direction = "bearish"
        else:
            direction = "mixed"

        market_intelligence = classify_market(benchmark_history)
        regime = market_intelligence["label"]

        headlines = await self._fetch_news(symbol)
        sentiment_result = {
            "sentiment": "neutral", "confidence": 0.0,
            "headline_count": len(headlines), "available": False,
        }
        if headlines:
            try:
                scored = await self.sentiment.analyze_batch_sentiment(headlines)
                valid = [x for x in scored if "error" not in x]
                if valid:
                    weights = {"positive": 1, "neutral": 0, "negative": -1}
                    mean = float(np.mean([weights[x["sentiment"]] for x in valid]))
                    label = "positive" if mean > 0.15 else "negative" if mean < -0.15 else "neutral"
                    sentiment_result = {
                        "sentiment": label,
                        "confidence": float(np.mean([x["confidence"] for x in valid])),
                        "headline_count": len(valid),
                        "available": True,
                        "headlines": headlines[:5],
                    }
            except Exception as exc:
                logger.warning("Sentiment inference unavailable: %s", exc)

        symbols = list(dict.fromkeys([symbol] + [s.strip().upper() for s in (portfolio_symbols or []) if s.strip()]))
        portfolio_series = []
        for item in symbols[:10]:
            try:
                hist = stock_history if item == symbol else self._clean_history(
                    await self.predictor.get_historical_data(item, "1y"), item
                )
                series = hist["Close"].pct_change().dropna().rename(item)
                portfolio_series.append(series)
            except Exception as exc:
                logger.warning("Skipping portfolio risk symbol %s: %s", item, exc)
        portfolio_returns = pd.concat(portfolio_series, axis=1, join="inner").dropna()
        risk = {"symbols_analyzed": list(portfolio_returns.columns), "annualized_volatility": None, "historical_var_95": None}
        if not portfolio_returns.empty:
            equal_weight_returns = portfolio_returns.mean(axis=1)
            risk = {
                "symbols_analyzed": list(portfolio_returns.columns),
                "annualized_volatility": float(equal_weight_returns.std(ddof=1) * np.sqrt(252)),
                "historical_var_95": float(np.percentile(equal_weight_returns, 5)),
                "observations": int(len(equal_weight_returns)),
                "method": "equal-weight historical daily returns",
            }

        # Each component is bounded and the final score is normalized over available evidence.
        trend_score = 70 if direction == "bullish" else 30 if direction == "bearish" else 50
        momentum_score = float(np.clip(50 + metrics["return_20d"] * 500, 0, 100))
        regime_score = 75 if regime == "bull" else 25 if regime == "bear" else 50
        sentiment_score = {"positive": 75, "neutral": 50, "negative": 25}[sentiment_result["sentiment"]]
        risk_value = risk["annualized_volatility"]
        risk_score = 50 if risk_value is None else float(np.clip(100 - risk_value * 100, 0, 100))
        components = [
            ("trend", trend_score, 0.30),
            ("momentum", momentum_score, 0.20),
            ("market_regime", regime_score, 0.15),
            ("news_sentiment", sentiment_score, 0.20 if sentiment_result["available"] else 0.0),
            ("risk", risk_score, 0.15 if risk_value is not None else 0.0),
        ]
        active_weight = sum(weight for _, _, weight in components)
        score = round(sum(value * weight for _, value, weight in components) / active_weight, 1)
        evidence = [{"factor": name, "score": round(value, 1), "weight": weight} for name, value, weight in components if weight > 0]
        confidence = "low" if len(evidence) < 4 or not sentiment_result["available"] else "moderate"
        result = {
            "symbol": symbol,
            "as_of": datetime.now(timezone.utc).isoformat(),
            "market_data": {"source": stock_history.attrs.get("data_source", "unknown"), "observations": metrics["observations"], "last_close": metrics["last_close"]},
            "data_quality": {"stock": stock_quality, "benchmark": benchmark_quality, "gate": "passed"},
            "market_regime": {"benchmark": benchmark_symbol, **market_intelligence, "benchmark_return_60d": benchmark["return_60d"]},
            "direction": {"label": direction, "method": "EMA20/EMA50 trend plus 20-day momentum; rules-based, not trained"},
            "technical_evidence": metrics,
            "fundamental_evidence": research_evidence["fundamentals"],
            "earnings_evidence": research_evidence["earnings"],
            "news_sentiment": sentiment_result,
            "portfolio_risk": risk,
            "research_score": {"score": score, "scale": "0-100; higher means more positive evidence, not probability", "confidence": confidence, "components": evidence},
            "limitations": [
                "Research score is an explainable heuristic, not a buy/sell recommendation.",
                "News sentiment depends on headlines returned by the market-data provider; missing headlines are not treated as positive.",
                "Fundamental and earnings evidence is reported only when returned by the provider; unavailable fields are not inferred.",
                "Portfolio risk uses equal-weight historical returns for the supplied symbols, not account holdings unless supplied.",
                "Market data can be delayed, incomplete, or revised.",
            ],
        }
        self.mlflow.log_metric("research_score", score)
        self.mlflow.log_param("research_direction", direction)
        self.mlflow.log_param("research_regime", regime)
        return result
