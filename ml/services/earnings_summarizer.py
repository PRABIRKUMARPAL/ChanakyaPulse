from transformers import pipeline, AutoTokenizer, AutoModelForSeq2SeqLM
import torch
from typing import Dict, Any
import logging
import asyncio

logger = logging.getLogger(__name__)

class EarningsSummarizer:
    def __init__(self, mlflow_client):
        self.mlflow_client = mlflow_client
        self.summarizer = None
        self.tokenizer = None
        self.model_loaded = False
        
    async def load_model(self):
        """Load the summarization model asynchronously"""
        if self.model_loaded:
            return
            
        try:
            loop = asyncio.get_event_loop()
            
            # Load model in thread to avoid blocking
            def _load_model():
                self.tokenizer = AutoTokenizer.from_pretrained("facebook/bart-large-cnn")
                self.summarizer = pipeline(
                    "summarization",
                    model="facebook/bart-large-cnn",
                    tokenizer=self.tokenizer,
                    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32
                )
            
            await loop.run_in_executor(None, _load_model)
            self.model_loaded = True
            logger.info("Summarization model loaded successfully")
            
        except Exception as e:
            logger.error(f"Error loading summarization model: {e}")
            raise
    
    async def summarize_transcript(self, transcript_text: str, max_length: int = 150) -> Dict[str, Any]:
        """Summarize earnings call transcript"""
        try:
            await self.load_model()
            
            if len(transcript_text.strip()) < 100:
                return {
                    "summary": "Transcript too short for meaningful summarization",
                    "key_points": [],
                    "sentiment": "neutral",
                    "confidence": 0.0
                }
            
            # Run summarization in thread
            loop = asyncio.get_event_loop()
            
            def _summarize():
                # Split long text into chunks if needed
                if len(transcript_text) > 2000:
                    chunks = [transcript_text[i:i+2000] for i in range(0, len(transcript_text), 2000)]
                    summaries = []
                    for chunk in chunks[:3]:  # Limit to first 3 chunks
                        summary = self.summarizer(
                            chunk,
                            max_length=max_length,
                            min_length=30,
                            do_sample=False
                        )
                        summaries.append(summary[0]['summary_text'])
                    return " ".join(summaries)
                else:
                    summary = self.summarizer(
                        transcript_text,
                        max_length=max_length,
                        min_length=30,
                        do_sample=False
                    )
                    return summary[0]['summary_text']
            
            summary = await loop.run_in_executor(None, _summarize)
            
            # Extract key points (simplified)
            key_points = self._extract_key_points(summary)
            
            # Basic sentiment analysis based on keywords
            sentiment, confidence = self._analyze_sentiment(summary)
            
            result = {
                "summary": summary,
                "key_points": key_points,
                "sentiment": sentiment,
                "confidence": confidence,
                "original_length": len(transcript_text),
                "summary_length": len(summary),
                "compression_ratio": len(summary) / len(transcript_text) if transcript_text else 0
            }
            
            # Log metrics
            self.mlflow_client.log_metric("summary_compression_ratio", result["compression_ratio"])
            self.mlflow_client.log_param("summary_max_length", max_length)
            
            return result
            
        except Exception as e:
            logger.error(f"Error summarizing transcript: {e}")
            raise
    
    def _extract_key_points(self, summary: str) -> list:
        """Extract key points from summary (simplified implementation)"""
        # This is a simplified version - could be enhanced with NLP techniques
        sentences = summary.split('. ')
        key_points = []
        
        important_keywords = ['growth', 'revenue', 'profit', 'increase', 'decrease', 
                             'outlook', 'forecast', 'target', 'dividend', 'buyback']
        
        for sentence in sentences:
            if any(keyword in sentence.lower() for keyword in important_keywords):
                key_points.append(sentence.strip())
        
        return key_points[:5]  # Return top 5 key points
    
    def _analyze_sentiment(self, text: str) -> tuple:
        """Basic sentiment analysis based on keywords"""
        positive_words = ['growth', 'increase', 'profit', 'success', 'strong', 'positive', 'beat']
        negative_words = ['decline', 'decrease', 'loss', 'weak', 'negative', 'miss', 'challenge']
        
        text_lower = text.lower()
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        
        total = positive_count + negative_count
        if total == 0:
            return "neutral", 0.5
        
        sentiment_score = positive_count / total
        confidence = abs(sentiment_score - 0.5) * 2  # Convert to 0-1 scale
        
        if sentiment_score > 0.6:
            return "positive", confidence
        elif sentiment_score < 0.4:
            return "negative", confidence
        else:
            return "neutral", confidence