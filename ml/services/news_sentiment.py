
from transformers import pipeline, AutoTokenizer
import torch
from typing import Dict, List, Any,Optional
import asyncio
import logging

logger = logging.getLogger(__name__)


class NewsSentimentAnalyzer:
    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client
        self.classifier  : Optional[Pipeline]= None
        self.tokenizer = None
        self.model_loaded = False

    async def load_model(self):
        """Load the sentiment analysis model asynchronously."""

        if self.model_loaded:
            return

        try:
            loop = asyncio.get_running_loop()

            def _load_model():
                model_name = (
                    "cardiffnlp/twitter-roberta-base-sentiment-latest"
                )

                self.tokenizer = AutoTokenizer.from_pretrained(
                    model_name
                )

                self.classifier = pipeline(
                    "sentiment-analysis",
                    model=model_name,
                    tokenizer=self.tokenizer,
                    torch_dtype=(
                        torch.float16
                        if torch.cuda.is_available()
                        else torch.float32
                    )
                )

            await loop.run_in_executor(None, _load_model)

            self.model_loaded = True
            logger.info(
                "Sentiment analysis model loaded successfully"
            )

        except Exception as e:
            logger.error(f"Error loading sentiment model: {e}")
            raise

    async def analyze_sentiment(
        self, news_text: str
    ) -> Dict[str, Any]:
        """Analyze sentiment of a single news item."""

        try:
            await self.load_model()

            if len(news_text.strip()) < 10:
                return {
                    "sentiment": "neutral",
                    "confidence": 0.5,
                    "label": "neutral",
                    "text_sample": news_text[:100]
                }

            loop = asyncio.get_running_loop()

            def _analyze():
                 if self.classifier is None:
                      raise RuntimeError("Sentiment model is not loaded")

                 result = self.classifier(
                   news_text[:512]
               )
                return result[0]
            analysis = await loop.run_in_executor(
                None, _analyze
            )

            # Map model labels to application sentiment
            sentiment_map = {
                "label_0": "negative",
                "label_1": "neutral",
                "label_2": "positive",
                "negative": "negative",
                "neutral": "neutral",
                "positive": "positive"
            }

            raw_label = str(
                analysis["label"]
            ).strip().lower()

            sentiment = sentiment_map.get(
                raw_label, "neutral"
            )

            result = {
                "sentiment": sentiment,
                "confidence": float(analysis["score"]),
                "label": raw_label,
                "text_sample": (
                    news_text[:100] + "..."
                    if len(news_text) > 100
                    else news_text
                )
            }

            # Log metrics
            self.mlflow_client.log_metric(
                "sentiment_confidence",
                result["confidence"]
            )

            self.mlflow_client.log_param(
                "sentiment_label",
                result["sentiment"]
            )

            return result

        except Exception as e:
            logger.error(
                f"Error analyzing sentiment: {e}"
            )
            raise

    async def analyze_batch_sentiment(
        self, news_items: List[str]
    ) -> List[Dict[str, Any]]:
        """Analyze sentiment for multiple news items."""

        try:
            await self.load_model()

            tasks = [
                self.analyze_sentiment(item)
                for item in news_items
            ]

            results = await asyncio.gather(
                *tasks,
                return_exceptions=True
            )

            processed_results = []

            for i, result in enumerate(results):

                if isinstance(result, Exception):
                    processed_results.append({
                        "sentiment": "neutral",
                        "confidence": 0.5,
                        "label": "ERROR",
                        "text_sample": (
                            news_items[i][:100]
                            if i < len(news_items)
                            else ""
                        ),
                        "error": str(result)
                    })

                else:
                    processed_results.append(result)

            # Calculate batch statistics
            sentiments = [
                r["sentiment"]
                for r in processed_results
                if "error" not in r
            ]

            if sentiments:
                sentiment_counts = {
                    "positive": sentiments.count("positive"),
                    "negative": sentiments.count("negative"),
                    "neutral": sentiments.count("neutral")
                }

                total = len(sentiments)

                sentiment_distribution = {
                    sentiment: count / total
                    for sentiment, count
                    in sentiment_counts.items()
                }

                # Log batch metrics
                self.mlflow_client.log_metric(
                    "batch_positive_rate",
                    sentiment_distribution["positive"]
                )

                self.mlflow_client.log_metric(
                    "batch_negative_rate",
                    sentiment_distribution["negative"]
                )

                self.mlflow_client.log_metric(
                    "batch_neutral_rate",
                    sentiment_distribution["neutral"]
                )

            return processed_results

        except Exception as e:
            logger.error(
                f"Error in batch sentiment analysis: {e}"
            )
            raise
