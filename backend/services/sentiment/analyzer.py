"""Review context and sentiment analysis service."""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from services.ai.provider import BaseLLMProvider, MockLLMProvider, get_llm_provider

logger = logging.getLogger(__name__)

POSITIVE_CUES = {
    'good', 'great', 'excellent', 'amazing', 'awesome', 'wonderful', 'fantastic',
    'love', 'loved', 'best', 'nice', 'friendly', 'helpful', 'delicious', 'clean',
    'fresh', 'pleasant', 'outstanding', 'superb', 'recommended', 'happy',
}
NEGATIVE_CUES = {
    'bad', 'poor', 'terrible', 'awful', 'horrible', 'worst', 'slow', 'rude',
    'dirty', 'cold', 'late', 'wait', 'waited', 'long', 'disappointed', 'unacceptable',
    'refund', 'lawsuit', 'lawyer', 'legal', 'sick', 'allergy', 'overcharged', 'scam',
    'angry', 'furious', 'broken', 'stale', 'unprofessional', 'never again',
}
CONTRAST_MARKERS = {'but', 'however', 'although', 'though', 'except', 'yet', 'unfortunately'}


@dataclass
class ReviewAnalysis:
    overall_sentiment: str
    customer_experience: str
    positive_feedback: list[str] = field(default_factory=list)
    negative_feedback: list[str] = field(default_factory=list)
    main_complaints: list[str] = field(default_factory=list)
    customer_intent: str = 'General Feedback'
    review_language: str = 'en'
    sensitive_content_indicators: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ReviewContextAnalyzer:
    """Analyzes review text + star rating to extract sentiment, complaints, intent, and language."""

    @staticmethod
    def detect_language(text: str) -> str:
        """Detect language using Unicode script ranges with English default."""
        if re.search(r'[\u0900-\u097F]', text):
            return 'hi'
        if re.search(r'[\u0B80-\u0BFF]', text):
            return 'ta'
        if re.search(r'[\u0C00-\u0C7F]', text):
            return 'te'
        if re.search(r'[\u0C80-\u0CFF]', text):
            return 'kn'
        if re.search(r'[\u0D00-\u0D7F]', text):
            return 'ml'
        return 'en'

    @classmethod
    def analyze(
        cls,
        review_text: str,
        star_rating: int,
        provider: BaseLLMProvider | None = None,
    ) -> ReviewAnalysis:
        provider = provider or get_llm_provider()
        detected_lang = cls.detect_language(review_text)

        if not isinstance(provider, MockLLMProvider):
            try:
                prompt = (
                    f'Analyze this customer review and return JSON with keys: '
                    f'overall_sentiment (Positive|Negative|Neutral|Mixed), '
                    f'customer_experience (short sentence), '
                    f'positive_feedback (list of strings), '
                    f'negative_feedback (list of strings), '
                    f'main_complaints (list of strings), '
                    f'customer_intent (short label), '
                    f'review_language (ISO 639-1 code), '
                    f'sensitive_content_indicators (list of strings).\n\n'
                    f'Star Rating: {star_rating}/5\n'
                    f'Review Text: {review_text}'
                )
                data = provider.generate_json(
                    prompt,
                    system_prompt='You are a precise customer feedback analyst. Consider both text and star rating; a 4-star review with a complaint must be Mixed.',
                )
                sentiment = data.get('overall_sentiment', 'Neutral')
                if sentiment not in ('Positive', 'Negative', 'Neutral', 'Mixed'):
                    sentiment = 'Neutral'
                return ReviewAnalysis(
                    overall_sentiment=sentiment,
                    customer_experience=str(data.get('customer_experience', '')),
                    positive_feedback=list(data.get('positive_feedback', [])),
                    negative_feedback=list(data.get('negative_feedback', [])),
                    main_complaints=list(data.get('main_complaints', [])),
                    customer_intent=str(data.get('customer_intent', 'General Feedback')),
                    review_language=str(data.get('review_language', detected_lang))[:20],
                    sensitive_content_indicators=list(data.get('sensitive_content_indicators', [])),
                )
            except Exception as exc:
                logger.warning('LLM context analysis failed, falling back to deterministic analyzer: %s', exc)

        return cls._heuristic_analyze(review_text, star_rating, detected_lang)

    @classmethod
    def _heuristic_analyze(cls, review_text: str, star_rating: int, detected_lang: str) -> ReviewAnalysis:
        lower = review_text.lower()
        tokens = set(re.findall(r"[a-z']+", lower))

        pos_hits = [w for w in POSITIVE_CUES if w in tokens]
        neg_hits = [w for w in NEGATIVE_CUES if w in tokens or ( ' ' in w and w in lower )]
        has_contrast = any(m in tokens for m in CONTRAST_MARKERS)

        # Extract complaint phrases
        complaints: list[str] = []
        if any(w in lower for w in ('slow', 'wait', 'waited', 'took too long', 'long time')):
            complaints.append('slow service / long wait time')
        if any(w in lower for w in ('rude', 'unprofessional', 'attitude', 'staff behaviour', 'staff behavior')):
            complaints.append('staff behaviour')
        if any(w in lower for w in ('refund', 'money back', 'reimburse')):
            complaints.append('refund request')
        if any(w in lower for w in ('cold', 'stale', 'quality', 'overcooked', 'undercooked')):
            complaints.append('product/food quality')
        if any(w in lower for w in ('dirty', 'unclean', 'hygiene')):
            complaints.append('cleanliness')
        if any(w in lower for w in ('overcharged', 'billing', 'charged twice', 'charge')):
            complaints.append('billing issue')

        # Determine sentiment combining text + star rating
        if (pos_hits and (neg_hits or complaints)) or (star_rating >= 4 and (neg_hits or complaints)) or (star_rating <= 2 and pos_hits and has_contrast):
            sentiment = 'Mixed'
        elif neg_hits or complaints or star_rating <= 2:
            sentiment = 'Negative'
        elif pos_hits or star_rating >= 4:
            sentiment = 'Positive'
        else:
            sentiment = 'Neutral'

        sensitive: list[str] = []
        if any(w in lower for w in ('lawyer', 'legal', 'sue', 'court', 'attorney', 'litigation')):
            sensitive.append('legal_threat')
        if any(w in lower for w in ('refund', 'money back', 'compensate', 'compensation')):
            sensitive.append('refund_request')
        if any(w in lower for w in ('sick', 'food poisoning', 'hospital', 'allergy', 'injury', 'medical')):
            sensitive.append('medical_complaint')
        if any(w in lower for w in ('fraud', 'scam', 'unauthorized charge', 'overcharged', 'credit card')):
            sensitive.append('financial_complaint')

        intent = 'General Feedback'
        if 'legal_threat' in sensitive:
            intent = 'Legal Escalation'
        elif 'refund_request' in sensitive:
            intent = 'Refund / Compensation Request'
        elif sentiment == 'Mixed':
            intent = 'Mixed Praise and Complaint'
        elif sentiment == 'Negative':
            intent = 'Service / Experience Complaint'
        elif sentiment == 'Positive':
            intent = 'Customer Appreciation'

        return ReviewAnalysis(
            overall_sentiment=sentiment,
            customer_experience=f'{star_rating}-star {sentiment.lower()} feedback',
            positive_feedback=pos_hits,
            negative_feedback=neg_hits or complaints,
            main_complaints=complaints,
            customer_intent=intent,
            review_language=detected_lang,
            sensitive_content_indicators=sensitive,
        )
