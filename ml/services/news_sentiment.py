import asyncio
import logging
from typing import Any, Dict, List, Optional

from core.config import settings

logger = logging.getLogger(__name__)


class NewsSentimentAnalyzer:
    """Lazy-loaded news sentiment classifier with normalized output labels."""

    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client
        self.classifier: Optional[Any] = None
        self.tokenizer = None
        self.model_loaded = False
        self._load_lock = asyncio.Lock()
        self._inference_lock = asyncio.Lock()

    async def load_model(self):
        if self.model_loaded:
            return
        async with self._load_lock:
            if self.model_loaded:
                return

            loop = asyncio.get_running_loop()

            def _load():
                # Keep heavyweight model dependencies out of module import and API startup.
                import torch
                from transformers import AutoTokenizer, pipeline

                tokenizer = AutoTokenizer.from_pretrained(settings.SENTIMENT_MODEL)
                classifier = pipeline(
                    "sentiment-analysis",
                    model=settings.SENTIMENT_MODEL,
                    tokenizer=tokenizer,
                    device=0 if settings.ENABLE_GPU and torch.cuda.is_available() else -1,
                )
                return tokenizer, classifier

            self.tokenizer, self.classifier = await loop.run_in_executor(None, _load)
            self.model_loaded = True
            logger.info("Sentiment model loaded: %s", settings.SENTIMENT_MODEL)

    @staticmethod
    def _normalize_label(label: str) -> str:
        value = str(label).strip().lower().replace(" ", "_")
        mapping = {
            "label_0": "negative",
            "negative": "negative",
            "label_1": "neutral",
            "neutral": "neutral",
            "label_2": "positive",
            "positive": "positive",
        }
        if value not in mapping:
            raise ValueError(f"Unsupported sentiment label returned by model: {label!r}")
        return mapping[value]

    async def analyze_sentiment(self, news_text: str) -> Dict[str, Any]:
        text = news_text.strip()
        if not text:
            raise ValueError("news_text must not be empty")

        await self.load_model()
        loop = asyncio.get_running_loop()

        def _predict():
            if self.classifier is None:
                raise RuntimeError("Sentiment classifier is not initialized")
            return self.classifier(text, truncation=True)[0]

        # A shared Transformers pipeline is not assumed to be thread-safe.
        async with self._inference_lock:
            analysis = await loop.run_in_executor(None, _predict)

        raw_label = str(analysis.get("label", ""))
        result = {
            "sentiment": self._normalize_label(raw_label),
            "confidence": float(analysis.get("score", 0.0)),
            "label": raw_label,
            "text_sample": text[:100] + ("..." if len(text) > 100 else ""),
            "model": settings.SENTIMENT_MODEL,
        }
        self.mlflow_client.log_metric("sentiment_confidence", result["confidence"])
        self.mlflow_client.log_param("sentiment_label", result["sentiment"])
        return result

    async def analyze_batch_sentiment(self, news_items: List[str]) -> List[Dict[str, Any]]:
        if not news_items:
            raise ValueError("news_items must contain at least one item")

        results = []
        for item in news_items:
            try:
                results.append(await self.analyze_sentiment(item))
            except Exception as exc:
                results.append({
                    "sentiment": "neutral",
                    "confidence": 0.0,
                    "label": "ERROR",
                    "text_sample": item[:100],
                    "error": str(exc),
                })

        valid = [item["sentiment"] for item in results if "error" not in item]
        if valid:
            total = len(valid)
            for label in ("positive", "negative", "neutral"):
                self.mlflow_client.log_metric(
                    f"batch_{label}_rate", valid.count(label) / total
                )
        return results
