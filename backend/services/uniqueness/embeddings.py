"""SentenceTransformer embedding service with thread-safe lazy model caching."""

from __future__ import annotations

import logging
import threading
from typing import Dict

from django.conf import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generates normalized dense semantic embeddings using Sentence Transformers."""

    _models: Dict[str, object] = {}
    _lock = threading.Lock()

    @classmethod
    def get_model(cls, model_name: str | None = None):
        name = model_name or settings.EMBEDDING_MODEL
        with cls._lock:
            if name not in cls._models:
                from sentence_transformers import SentenceTransformer

                logger.info('Loading SentenceTransformer model: %s', name)
                try:
                    cls._models[name] = SentenceTransformer(name, local_files_only=True)
                except Exception:
                    cls._models[name] = SentenceTransformer(name)
            return cls._models[name]

    @classmethod
    def encode(cls, text: str, model_name: str | None = None) -> list[float]:
        model = cls.get_model(model_name)
        vector = model.encode(text, normalize_embeddings=True)
        return [float(x) for x in vector.tolist()]
