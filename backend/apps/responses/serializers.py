"""Serializers for generated responses, uniqueness config, guardrails, history, and bulk jobs."""

from rest_framework import serializers
from apps.approvals.models import ApprovalLog
from apps.publishing.models import PublishingAttempt
from apps.responses.models import (
    BulkGenerationJob,
    GeneratedResponse,
    GuardrailFlag,
    ResponseHistory,
    UniquenessConfig,
)


class GuardrailFlagSerializer(serializers.ModelSerializer):
    class Meta:
        model = GuardrailFlag
        fields = [
            'id',
            'flag_category',
            'severity',
            'explanation',
            'requires_manual_approval',
            'created_at',
        ]


class ApprovalLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApprovalLog
        fields = [
            'id',
            'action',
            'action_by',
            'comments',
            'previous_response_text',
            'action_date',
        ]


class PublishingAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = PublishingAttempt
        fields = [
            'id',
            'status',
            'provider',
            'external_reply_id',
            'error_message',
            'attempted_at',
        ]


class GeneratedResponseSerializer(serializers.ModelSerializer):
    external_review_id = serializers.CharField(source='review.external_review_id', read_only=True)
    review_text = serializers.CharField(source='review.review_text', read_only=True)
    star_rating = serializers.IntegerField(source='review.star_rating', read_only=True)
    reviewer_name = serializers.CharField(source='review.reviewer_name', read_only=True)
    review_date = serializers.DateTimeField(source='review.review_date', read_only=True)
    customer_intent = serializers.CharField(source='review.customer_intent', read_only=True)
    analysis_details = serializers.JSONField(source='review.analysis_details', read_only=True)
    business_name = serializers.CharField(source='business.business_name', read_only=True)
    brand_name = serializers.CharField(source='brand.brand_name', read_only=True)
    guardrail_flags = GuardrailFlagSerializer(many=True, read_only=True)
    approval_logs = ApprovalLogSerializer(many=True, read_only=True)

    class Meta:
        model = GeneratedResponse
        fields = [
            'id',
            'review',
            'external_review_id',
            'review_text',
            'star_rating',
            'reviewer_name',
            'review_date',
            'customer_intent',
            'analysis_details',
            'business',
            'business_name',
            'brand',
            'brand_name',
            'generated_response',
            'response_language',
            'sentiment',
            'maximum_similarity',
            'uniqueness_score',
            'most_similar_response',
            'similarity_level',
            'uniqueness_flagged',
            'guardrail_status',
            'approval_status',
            'publishing_status',
            'manual_publishing_status',
            'manually_published_at',
            'manually_published_by',
            'requires_manual_review',
            'manual_review_reason',
            'generation_attempts',
            'error_details',
            'generated_at',
            'approved_at',
            'published_at',
            'created_at',
            'updated_at',
            'guardrail_flags',
            'approval_logs',
        ]
        read_only_fields = [
            'id',
            'review',
            'business',
            'brand',
            'generated_response',
            'response_language',
            'sentiment',
            'maximum_similarity',
            'uniqueness_score',
            'most_similar_response',
            'similarity_level',
            'uniqueness_flagged',
            'guardrail_status',
            'approval_status',
            'publishing_status',
            'manual_publishing_status',
            'manually_published_at',
            'manually_published_by',
            'requires_manual_review',
            'manual_review_reason',
            'generation_attempts',
            'error_details',
            'generated_at',
            'approved_at',
            'published_at',
            'created_at',
            'updated_at',
        ]


class ResponseHistorySerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source='brand.brand_name', read_only=True)
    business_name = serializers.CharField(source='business.business_name', read_only=True)
    external_review_id = serializers.CharField(source='review.external_review_id', read_only=True)
    approval_status = serializers.CharField(
        source='generated_response_record.approval_status', read_only=True, default='Pending'
    )
    manual_publishing_status = serializers.CharField(
        source='generated_response_record.manual_publishing_status', read_only=True, default='Not Ready'
    )

    class Meta:
        model = ResponseHistory
        fields = [
            'id',
            'brand',
            'brand_name',
            'business',
            'business_name',
            'review',
            'external_review_id',
            'generated_response_record',
            'generated_response',
            'response_status',
            'approval_status',
            'manual_publishing_status',
            'created_at',
        ]


class UniquenessConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = UniquenessConfig
        fields = [
            'id',
            'similarity_threshold',
            'max_regeneration_attempts',
            'comparison_scope',
            'embedding_model',
            'include_rejected_in_history',
            'updated_at',
        ]
        read_only_fields = ['id', 'updated_at']

    def validate_similarity_threshold(self, value: float) -> float:
        if value < 0.1 or value > 0.99:
            raise serializers.ValidationError('Similarity threshold must be between 0.10 and 0.99.')
        return value

    def validate_max_regeneration_attempts(self, value: int) -> int:
        if value < 1 or value > 10:
            raise serializers.ValidationError('Max regeneration attempts must be between 1 and 10.')
        return value


class BulkGenerationJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = BulkGenerationJob
        fields = [
            'id',
            'status',
            'total_reviews',
            'processed_count',
            'success_count',
            'failed_count',
            'error_details',
            'created_at',
            'updated_at',
        ]
