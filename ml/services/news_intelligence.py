"""News collection, normalization and sentiment intelligence for equities."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from datetime import datetime, timezone
from typing import Any

import yfinance as yf

logger = logging.getLogger(__name__)


class NewsIntelligence:
    """Collect provider headlines and produce transparent, timestamped sentiment."""

    def __init__(self, sentiment_analyzer, cache_ttl_seconds: int = 300, max_items: int = 30):
        self.sentiment = sentiment_analyzer
        self.cache_ttl_seconds = max(0, cache_ttl_seconds)
        self.max_items = max(1, min(max_items, 100))
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._lock = asyncio.Lock()

    @staticmethod
    def _published_at(item: dict[str, Any]) -> tuple[str | None, int | None]:
        content = item.get("content") or {}
        raw = content.get("pubDate") or content.get("displayTime")
        timestamp = content.get("providerPublishTime") or item.get("providerPublishTime")
        if timestamp is None and raw:
            try:
                parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
                timestamp = int(parsed.timestamp())
            except (TypeError, ValueError, OverflowError):
                timestamp = None
        if timestamp is None:
            return None, None
        try:
            stamp = int(timestamp)
            return datetime.fromtimestamp(stamp, timezone.utc).isoformat(), stamp
        except (TypeError, ValueError, OverflowError, OSError):
            return None, None

    @classmethod
    def _normalize(cls, symbol: str, raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        normalized: list[dict[str, Any]] = []
        for item in raw_items:
            content = item.get("content") or {}
            title = content.get("title") or item.get("title")
            if not isinstance(title, str) or not title.strip():
                continue
            title = " ".join(title.split())[:1000]
            key = hashlib.sha256(title.casefold().encode("utf-8")).hexdigest()
            if key in seen:
                continue
            seen.add(key)
            published_at, published_ts = cls._published_at(item)
            provider = content.get("provider") or item.get("provider") or {}
            canonical = content.get("canonicalUrl") or item.get("link") or {}
            url = canonical.get("url") if isinstance(canonical, dict) else canonical
            normalized.append({
                "id": key[:16],
                "symbol": symbol,
                "title": title,
                "publisher": provider.get("displayName") if isinstance(provider, dict) else None,
                "url": url if isinstance(url, str) else None,
                "published_at": published_at,
                "published_timestamp": published_ts,
                "event": cls._classify_event(title),
            })
        normalized.sort(key=lambda x: x["published_timestamp"] or 0, reverse=True)
        return normalized

    @staticmethod
    def _classify_event(title: str) -> dict[str, Any]:
        text = title.casefold()
        categories = {
            "earnings": ("earnings", "results", "revenue", "profit", "quarterly"),
            "guidance": ("guidance", "outlook", "forecast", "expects", "raises its outlook"),
            "merger_acquisition": ("merger", "acquisition", "acquires", "buyout", "stake purchase"),
            "regulatory": (" sebi ", "regulator", "regulatory", "approval", "ban", "investigation"),
            "legal": ("lawsuit", "court", "litigation", "fraud", "penalty"),
            "leadership": ("ceo", "resigns", "appointed", "chairman", "managing director"),
            "corporate_action": ("dividend", "buyback", "bonus issue", "stock split"),
            "product_business": ("launches", "product launch", "contract win", "order win", "partnership"),
            "analyst_rating": ("upgrade", "downgrade", "price target", "rating"),
        }
        matched = [name for name, terms in categories.items() if any(term in f" {text} " for term in terms)]
        high_attention = {"earnings", "guidance", "merger_acquisition", "regulatory", "legal"}
        medium_attention = {"leadership", "corporate_action", "product_business", "analyst_rating"}
        if high_attention.intersection(matched):
            attention = "high"
        elif medium_attention.intersection(matched):
            attention = "medium"
        else:
            attention = "low"
        return {
            "categories": matched or ["general"],
            "potential_event": bool(matched),
            "attention_level": attention,
            "impact_assessment": "headline_triage_only_requires_source_and_fundamental_verification",
        }

    @staticmethod
    def _fetch(symbol: str, limit: int) -> list[dict[str, Any]]:
        try:
            raw = yf.Ticker(symbol).news or []
            return raw[:limit]
        except Exception as exc:
            logger.warning("News provider failed for %s: %s", symbol, exc)
            return []

    async def analyze(self, symbol: str, limit: int = 20) -> dict[str, Any]:
        normalized_symbol = symbol.strip().upper()
        if not normalized_symbol or len(normalized_symbol) > 20:
            raise ValueError("A valid ticker symbol is required")
        limit = max(1, min(int(limit), self.max_items))
        async with self._lock:
            now = time.monotonic()
            cached = self._cache.get(normalized_symbol)
            if cached and now - cached[0] < self.cache_ttl_seconds:
                result = dict(cached[1])
                result["cache_hit"] = True
                return result

            loop = asyncio.get_running_loop()
            raw = await loop.run_in_executor(None, self._fetch, normalized_symbol, limit)
            articles = self._normalize(normalized_symbol, raw)
            if not articles:
                result = {
                    "available": False,
                    "symbol": normalized_symbol,
                    "reason": "no_news_available",
                    "article_count": 0,
                    "articles": [],
                    "sentiment": {"label": "unknown", "score": None, "confidence": None},
                    "cache_hit": False,
                    "limitations": ["No provider headlines were returned; absence of news is not neutral or positive evidence."],
                }
                self._cache[normalized_symbol] = (time.monotonic(), result)
                return result

            scored = await self.sentiment.analyze_batch_sentiment([a["title"] for a in articles])
            valid = [(article, score) for article, score in zip(articles, scored) if "error" not in score]
            weights = {"positive": 1.0, "neutral": 0.0, "negative": -1.0}
            if not valid:
                sentiment = {"label": "unknown", "score": None, "confidence": None}
            else:
                now_ts = datetime.now(timezone.utc).timestamp()
                weighted: list[tuple[float, float]] = []
                confidences = []
                for article, score in valid:
                    age_days = max(0.0, (now_ts - article["published_timestamp"]) / 86400) if article["published_timestamp"] else 30.0
                    recency_weight = 0.5 ** (age_days / 3.0)
                    weighted.append((weights[score["sentiment"]], recency_weight))
                    confidences.append(float(score["confidence"]))
                total_weight = sum(weight for _, weight in weighted)
                sentiment_score = sum(value * weight for value, weight in weighted) / total_weight
                label = "positive" if sentiment_score >= 0.15 else "negative" if sentiment_score <= -0.15 else "neutral"
                sentiment = {
                    "label": label,
                    "score": round(float(sentiment_score), 4),
                    "confidence": round(sum(confidences) / len(confidences), 4),
                    "method": "recency-weighted mean of headline sentiment labels",
                    "scored_articles": len(valid),
                }
            result = {
                "available": bool(valid),
                "symbol": normalized_symbol,
                "article_count": len(articles),
                "sentiment": sentiment,
                "articles": [
                    {**article, "sentiment": score.get("sentiment", "unknown"),
                     "confidence": score.get("confidence", 0.0)}
                    for article, score in zip(articles, scored)
                ],
                "source": "Yahoo Finance news via yfinance",
                "as_of": datetime.now(timezone.utc).isoformat(),
                "cache_hit": False,
                "limitations": [
                    "Headlines are provider-selected and may be incomplete or duplicated across publishers.",
                    "Headline sentiment is not a measure of verified company impact or future returns.",
                    "Articles without publication timestamps receive the lowest recency weight.",
                ],
            }
            self._cache[normalized_symbol] = (time.monotonic(), result)
            return result
