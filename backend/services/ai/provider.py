"""LLM provider abstraction supporting Gemini, OpenAI, and deterministic local mock mode."""

from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)


class AIProviderError(Exception):
    """Raised when an AI provider call fails or is misconfigured."""


class BaseLLMProvider(ABC):
    """Abstract interface for AI text and structured JSON generation."""

    provider_name: str = 'base'

    @abstractmethod
    def generate_text(self, prompt: str, system_prompt: str = '', temperature: float = 0.7) -> str:
        """Generate a plain-text response."""

    @abstractmethod
    def generate_json(self, prompt: str, system_prompt: str = '') -> dict[str, Any]:
        """Generate a JSON object response."""


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider via google-genai SDK."""

    provider_name = 'gemini'

    def __init__(self, api_key: str, model_name: str, timeout_seconds: float = 30.0):
        if not api_key:
            raise AIProviderError('GEMINI_API_KEY is not configured.')
        from google import genai
        from google.genai import types

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
        )
        self.model_name = model_name

    def generate_text(self, prompt: str, system_prompt: str = '', temperature: float = 0.7) -> str:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system_prompt or None,
            temperature=temperature,
        )
        last_exc: Exception | None = None
        for _ in range(2):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=config,
                )
                return (response.text or '').strip()
            except Exception as exc:
                last_exc = exc
        raise AIProviderError(f'Gemini request failed after retries: {last_exc}') from last_exc

    def generate_json(self, prompt: str, system_prompt: str = '') -> dict[str, Any]:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system_prompt or None,
            temperature=0.2,
            response_mime_type='application/json',
        )
        last_exc: Exception | None = None
        for _ in range(2):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=config,
                )
                raw = (response.text or '{}').strip()
                return json.loads(raw)
            except Exception as exc:
                last_exc = exc
        raise AIProviderError(f'Gemini JSON request failed after retries: {last_exc}') from last_exc


class OpenAIProvider(BaseLLMProvider):
    """OpenAI provider via official openai SDK."""

    provider_name = 'openai'

    def __init__(self, api_key: str, model_name: str, timeout_seconds: float = 30.0):
        if not api_key:
            raise AIProviderError('OPENAI_API_KEY is not configured.')
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key, timeout=timeout_seconds, max_retries=2)
        self.model_name = model_name

    def generate_text(self, prompt: str, system_prompt: str = '', temperature: float = 0.7) -> str:
        messages = []
        if system_prompt:
            messages.append({'role': 'system', 'content': system_prompt})
        messages.append({'role': 'user', 'content': prompt})
        resp = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=temperature,
        )
        return (resp.choices[0].message.content or '').strip()

    def generate_json(self, prompt: str, system_prompt: str = '') -> dict[str, Any]:
        messages = []
        if system_prompt:
            messages.append({'role': 'system', 'content': system_prompt})
        messages.append({'role': 'user', 'content': prompt})
        resp = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=0.2,
            response_format={'type': 'json_object'},
        )
        raw = (resp.choices[0].message.content or '{}').strip()
        return json.loads(raw)


class MockLLMProvider(BaseLLMProvider):
    """Clearly labelled local/testing AI provider that generates contextual, varied responses."""

    provider_name = 'mock'

    def generate_text(self, prompt: str, system_prompt: str = '', temperature: float = 0.7) -> str:
        # Extract structured context from prompt
        ctx = self._parse_prompt_context(prompt)
        avoid_texts = self._parse_avoid_texts(prompt)
        reply = self._compose_contextual_reply(ctx)
        if reply in avoid_texts:
            for offset in range(1, 6):
                alt_ctx = dict(ctx, attempt=ctx['attempt'] + offset)
                candidate = self._compose_contextual_reply(alt_ctx)
                if candidate not in avoid_texts:
                    return candidate
        return reply

    def generate_json(self, prompt: str, system_prompt: str = '') -> dict[str, Any]:
        return {}

    @staticmethod
    def _parse_avoid_texts(prompt: str) -> set[str]:
        avoid: set[str] = set()
        for line in prompt.splitlines():
            if line.startswith('- '):
                avoid.add(line[2:].strip())
        return avoid

    @staticmethod
    def _parse_prompt_context(prompt: str) -> dict[str, Any]:
        def _extract(label: str, default: str = '') -> str:
            m = re.search(rf'^{re.escape(label)}:\s*(.+)$', prompt, re.MULTILINE)
            return m.group(1).strip() if m else default

        return {
            'brand_name': _extract('Brand', 'Our Brand'),
            'business_name': _extract('Business', 'Our Store'),
            'category': _extract('Category', 'business'),
            'location': _extract('Location', ''),
            'reviewer': _extract('Reviewer', 'Valued Guest'),
            'rating': _extract('Star Rating', '5'),
            'sentiment': _extract('Sentiment', 'Positive'),
            'language': _extract('Target Language', 'en'),
            'tone': _extract('Brand Tone', 'Professional'),
            'review_text': _extract('Review Text', ''),
            'positives': _extract('Positive Feedback', ''),
            'negatives': _extract('Negative Feedback', ''),
            'complaints': _extract('Main Complaints', ''),
            'attempt': int(_extract('Attempt', '1') or 1),
        }

    @classmethod
    def _compose_contextual_reply(cls, ctx: dict[str, Any]) -> str:
        lang = ctx['language'].lower()
        sentiment = ctx['sentiment']
        business = ctx['business_name']
        brand = ctx['brand_name']
        reviewer = ctx['reviewer']
        review_lower = ctx['review_text'].lower()
        attempt = ctx['attempt']
        tone = ctx['tone']
        complaints = ctx['complaints']
        positives = ctx['positives']

        greeting_name = reviewer if reviewer and reviewer.lower() != 'anonymous' else ''
        name_part = f' {greeting_name}' if greeting_name else ''

        if lang.startswith('hi'):
            return cls._hindi_reply(ctx, name_part)
        if lang.startswith('ta'):
            return cls._tamil_reply(ctx, name_part)

        # Distinct contextual angles per attempt so regeneration explores genuinely different phrasing
        if sentiment == 'Positive':
            angles = [
                (
                    f"Hi{name_part}, thank you for sharing your kind words about {business}! "
                    f"Knowing that you enjoyed your visit{f' ({positives})' if positives else ''} "
                    f"truly motivates our {brand} team. We look forward to welcoming you back soon."
                ),
                (
                    f"Dear{name_part or ' Guest'}, we appreciate you taking a moment to rate {business}. "
                    f"Our crew works hard to deliver a memorable experience, and your feedback "
                    f"encourages everyone across {brand}. Hope to see you again!"
                ),
                (
                    f"Thank you{name_part} for the wonderful review of {business}! "
                    f"Feedback like yours lets us know our commitment to quality is resonating. "
                    f"We'd love to host you again on your next visit."
                ),
                (
                    f"We're thrilled you had a great time at {business}{name_part}! "
                    f"Thank you for supporting {brand}—we can't wait to serve you again."
                ),
            ]
            # Tailor to specific short review keywords
            if 'staff' in review_lower and attempt == 1:
                return (
                    f"Hi{name_part}, thank you for recognizing our team at {business}! "
                    f"We'll be sure to pass along your compliment to the staff—it means a lot to all of us at {brand}."
                )
            if 'service' in review_lower and attempt == 1:
                return (
                    f"Thank you{name_part} for highlighting the service at {business}. "
                    f"Delivering attentive care is a top priority for {brand}, and we're glad it stood out during your visit."
                )
            return angles[(attempt - 1) % len(angles)]

        if sentiment == 'Mixed':
            angles = [
                (
                    f"Hi{name_part}, thank you for your candid feedback about {business}. "
                    f"We're glad to hear you enjoyed {positives or 'parts of your visit'}, "
                    f"and we sincerely apologize for the shortfall regarding {complaints or negatives or 'your experience'}. "
                    f"Our {brand} team is reviewing this so your next visit is seamless."
                ),
                (
                    f"Dear{name_part or ' Guest'}, we value your balanced review of {business}. "
                    f"While it's encouraging that {positives or 'some aspects met expectations'}, "
                    f"we take your concern about {complaints or negatives or 'the issue raised'} seriously and are addressing it with our local team."
                ),
                (
                    f"Thank you{name_part} for letting us know what worked well and where {business} fell short. "
                    f"We appreciate your praise for {positives or 'the highlights'}, and we're actively working to improve "
                    f"{complaints or negatives or 'the areas mentioned'}."
                ),
            ]
            return angles[(attempt - 1) % len(angles)]

        if sentiment == 'Negative':
            issue_phrase = complaints or negatives or 'the experience you described'
            if 'wait' in review_lower or 'slow' in review_lower or 'long' in review_lower:
                wait_angles = [
                    (
                        f"Hi{name_part}, we sincerely apologize for the delay you experienced at {business}. "
                        f"Prompt service matters to us at {brand}, and we are reviewing our staffing and pacing "
                        f"to prevent long wait times going forward."
                    ),
                    (
                        f"Dear{name_part or ' Guest'}, thank you for bringing the slow service at {business} to our attention. "
                        f"We understand how frustrating waiting can be and are sharing your feedback with our store leadership to improve turnaround."
                    ),
                    (
                        f"We're sorry your visit to {business} took longer than expected{name_part}. "
                        f"Your time is valuable, and our team is looking into what caused the bottleneck so we can serve you faster next time."
                    ),
                    (
                        f"Thank you for letting us know about the wait at {business}{name_part}. "
                        f"Providing timely, attentive service is a priority for {brand}, and we are actively addressing speed of service."
                    ),
                    (
                        f"We regret the extended wait you encountered at {business}{name_part}. "
                        f"Our operations team is reviewing peak-hour workflows to deliver a much smoother experience."
                    ),
                ]
                return wait_angles[(attempt - 1) % len(wait_angles)]

            angles = [
                (
                    f"Hi{name_part}, we are truly sorry that your visit to {business} did not meet expectations "
                    f"regarding {issue_phrase}. We take your concerns seriously and are reviewing this with our {brand} management team."
                ),
                (
                    f"Dear{name_part or ' Guest'}, thank you for sharing this feedback about {business}. "
                    f"We apologize for the frustration caused by {issue_phrase} and would welcome the chance to look into this further with you."
                ),
                (
                    f"We regret hearing about {issue_phrase} at {business}{name_part}. "
                    f"Providing a {tone.lower()} standard of care is important to {brand}, and we are addressing your feedback internally."
                ),
            ]
            return angles[(attempt - 1) % len(angles)]

        # Neutral
        neutral_angles = [
            (
                f"Hi{name_part}, thank you for taking the time to share your thoughts on {business}. "
                f"We appreciate your feedback and continually look for ways to make every {brand} visit even better."
            ),
            (
                f"Dear{name_part or ' Guest'}, thanks for reviewing {business}. "
                f"Every piece of customer input helps our team refine the experience."
            ),
        ]
        return neutral_angles[(attempt - 1) % len(neutral_angles)]

    @staticmethod
    def _hindi_reply(ctx: dict[str, Any], name_part: str) -> str:
        business = ctx['business_name']
        sentiment = ctx['sentiment']
        if sentiment == 'Negative':
            return (
                f"नमस्ते{name_part}, {business} में आपके अनुभव के लिए हमें खेद है। "
                f"आपकी प्रतिक्रिया हमारे लिए महत्वपूर्ण है और हमारी टीम इस विषय पर सुधार के लिए कार्य कर रही है।"
            )
        if sentiment == 'Mixed':
            return (
                f"नमस्ते{name_part}, {business} पर अपनी ईमानदार प्रतिक्रिया साझा करने के लिए धन्यवाद। "
                f"हमें खुशी है कि आपको कुछ पहलू पसंद आए, और आपकी चिंताओं को दूर करने के लिए हम प्रयास कर रहे हैं।"
            )
        return (
            f"नमस्ते{name_part}, {business} पर अपने शानदार अनुभव को साझा करने के लिए बहुत-बहुत धन्यवाद! "
            f"हम जल्द ही आपका फिर से स्वागत करने के लिए उत्सुक हैं।"
        )

    @staticmethod
    def _tamil_reply(ctx: dict[str, Any], name_part: str) -> str:
        business = ctx['business_name']
        sentiment = ctx['sentiment']
        if sentiment == 'Negative':
            return (
                f"வணக்கம்{name_part}, {business}-ல் ஏற்பட்ட அசௌகரியத்திற்கு எங்கள் வருத்தத்தைத் தெரிவித்துக் கொள்கிறோம். "
                f"உங்கள் கருத்தை எங்கள் குழுவினர் கவனத்தில் கொண்டு சேவையை மேம்படுத்த நடவடிக்கை எடுத்து வருகின்றனர்."
            )
        if sentiment == 'Mixed':
            return (
                f"வணக்கம்{name_part}, {business} குறித்த உங்கள் கருத்திற்கு நன்றி. "
                f"நல்ல அனுபவத்தைப் பாராட்டுவதோடு, நீங்கள் குறிப்பிட்ட குறையையும் சரி செய்ய முயற்சிக்கிறோம்."
            )
        return (
            f"வணக்கம்{name_part}, {business}-ல் உங்கள் இனிய அனுபவத்தைப் பகிர்ந்தமைக்கு மிக்க நன்றி! "
            f"மீண்டும் உங்களை வரவேற்க ஆவலாக உள்ளோம்."
        )


def get_llm_provider() -> BaseLLMProvider:
    """Instantiate the configured LLM provider."""
    provider = settings.AI_PROVIDER
    if provider == 'gemini':
        return GeminiProvider(settings.GEMINI_API_KEY, settings.GEMINI_MODEL)
    if provider == 'openai':
        return OpenAIProvider(settings.OPENAI_API_KEY, settings.OPENAI_MODEL)
    return MockLLMProvider()
