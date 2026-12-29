import asyncio
from datetime import datetime, timezone

from services.news_intelligence import NewsIntelligence


def test_normalize_deduplicates_and_sorts_headlines():
    raw = [
        {"title": "Same headline", "providerPublishTime": 100, "provider": {"displayName": "A"}},
        {"title": "Same headline", "providerPublishTime": 200},
        {"title": "New headline", "providerPublishTime": 300},
    ]
    result = NewsIntelligence._normalize("ABC.NS", raw)
    assert [item["title"] for item in result] == ["New headline", "Same headline"]
    assert result[0]["published_timestamp"] == 300


def test_normalize_supports_nested_yahoo_content_shape():
    raw = [{
        "content": {
            "title": "Nested headline",
            "pubDate": "2026-12-29T10:00:00Z",
            "provider": {"displayName": "Publisher"},
            "canonicalUrl": {"url": "https://example.com/story"},
        }
    }]
    result = NewsIntelligence._normalize("ABC.NS", raw)
    assert result[0]["publisher"] == "Publisher"
    assert result[0]["url"] == "https://example.com/story"
    assert result[0]["published_at"].startswith("2026-12-29T10:00:00")


def test_analyze_reports_missing_news_as_unavailable(monkeypatch):
    class Sentiment:
        async def analyze_batch_sentiment(self, items):
            return []

    monkeypatch.setattr(NewsIntelligence, "_fetch", staticmethod(lambda symbol, limit: []))
    result = asyncio.run(NewsIntelligence(Sentiment()).analyze("ABC.NS"))
    assert result["available"] is False
    assert result["sentiment"]["label"] == "unknown"
    assert result["reason"] == "no_news_available"


def test_analyze_uses_sentiment_and_caches_result(monkeypatch):
    class Sentiment:
        async def analyze_batch_sentiment(self, items):
            return [{"sentiment": "positive", "confidence": 0.9} for _ in items]

    raw = [{"title": "Company reports strong growth", "providerPublishTime": int(datetime.now(timezone.utc).timestamp())}]
    calls = []
    monkeypatch.setattr(NewsIntelligence, "_fetch", staticmethod(lambda symbol, limit: calls.append(symbol) or raw))
    async def run():
        service = NewsIntelligence(Sentiment(), cache_ttl_seconds=300)
        first = await service.analyze("ABC.NS")
        second = await service.analyze("ABC.NS")
        return first, second
    first, second = asyncio.run(run())
    assert first["sentiment"]["label"] == "positive"
    assert first["cache_hit"] is False
    assert second["cache_hit"] is True
    assert len(calls) == 1


def test_invalid_symbol_rejected():
    class Sentiment:
        async def analyze_batch_sentiment(self, items):
            return []
    try:
        asyncio.run(NewsIntelligence(Sentiment()).analyze(" "))
        assert False, "Expected ValueError"
    except ValueError:
        pass


def test_news_event_attention_levels_are_triage_not_trade_signals():
    high = NewsIntelligence._classify_event("Company announces merger acquisition")
    medium = NewsIntelligence._classify_event("Company appoints new CEO")
    low = NewsIntelligence._classify_event("Market closes flat today")
    assert high["attention_level"] == "high"
    assert medium["attention_level"] == "medium"
    assert low["attention_level"] == "low"
    assert "triage_only" in high["impact_assessment"]
