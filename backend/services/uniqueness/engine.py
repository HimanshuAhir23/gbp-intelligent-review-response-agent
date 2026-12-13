"""Semantic Uniqueness Engine using cosine similarity against store & brand response history."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from apps.brands.models import Brand
from apps.businesses.models import Business
from apps.responses.models import ResponseHistory, UniquenessConfig
from services.uniqueness.embeddings import EmbeddingService


@dataclass
class UniquenessResult:
    """Outcome of comparing a candidate response against historical responses."""

    embedding: list[float]
    maximum_similarity: float
    uniqueness_score: float
    most_similar_response: str
    most_similar_history_id: int | None
    similarity_level: str
    exceeds_threshold: bool
    compared_count: int
    comparison_scope: str
    threshold_used: float


class UniquenessEngine:
    """Compares candidate responses against store-level and brand-level response history."""

    @staticmethod
    def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        a = np.asarray(vec_a, dtype=np.float32)
        b = np.asarray(vec_b, dtype=np.float32)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        sim = float(np.dot(a, b) / (norm_a * norm_b))
        return max(0.0, min(1.0, sim))

    @classmethod
    def classify_similarity(cls, max_sim: float, threshold: float) -> str:
        if max_sim > threshold:
            return 'High Similarity'
        if max_sim >= 0.65:
            return 'Moderate Similarity'
        return 'Unique'

    @classmethod
    def evaluate(
        cls,
        candidate_text: str,
        brand: Brand,
        business: Business,
        exclude_generated_response_id: int | None = None,
        config: UniquenessConfig | None = None,
    ) -> UniquenessResult:
        config = config or UniquenessConfig.get_active()
        candidate_embedding = EmbeddingService.encode(
            candidate_text, model_name=config.embedding_model
        )

        qs = ResponseHistory.objects.all()
        if config.comparison_scope == 'store':
            qs = qs.filter(business=business)
        else:
            qs = qs.filter(brand=brand)

        if not config.include_rejected_in_history:
            qs = qs.exclude(response_status='Rejected')

        if exclude_generated_response_id is not None:
            qs = qs.exclude(generated_response_record_id=exclude_generated_response_id)

        history_rows = list(
            qs.only('id', 'generated_response', 'embedding_data').order_by('-created_at')[:500]
        )

        max_sim = 0.0
        most_similar_text = ''
        most_similar_id = None

        for row in history_rows:
            hist_emb = row.embedding_data
            if not hist_emb:
                hist_emb = EmbeddingService.encode(
                    row.generated_response, model_name=config.embedding_model
                )
            sim = cls.cosine_similarity(candidate_embedding, hist_emb)
            if sim > max_sim:
                max_sim = sim
                most_similar_text = row.generated_response
                most_similar_id = row.id

        max_sim_rounded = round(max_sim, 4)
        # Documented formula: Uniqueness Score = (1 - Maximum Similarity) * 100
        uniqueness_score = round(max(0.0, min(100.0, (1.0 - max_sim) * 100.0)), 2)

        return UniquenessResult(
            embedding=candidate_embedding,
            maximum_similarity=max_sim_rounded,
            uniqueness_score=uniqueness_score,
            most_similar_response=most_similar_text,
            most_similar_history_id=most_similar_id,
            similarity_level=cls.classify_similarity(max_sim, config.similarity_threshold),
            exceeds_threshold=max_sim > config.similarity_threshold,
            compared_count=len(history_rows),
            comparison_scope=config.comparison_scope,
            threshold_used=config.similarity_threshold,
        )
