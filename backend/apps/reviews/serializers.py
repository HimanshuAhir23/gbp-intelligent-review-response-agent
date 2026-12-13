"""Serializers for Review ingestion and ImportBatch tracking."""

from rest_framework import serializers
from apps.imports.models import ImportBatch
from apps.reviews.models import Review
from common.sanitization import sanitize_text


class ImportBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportBatch
        fields = [
            'id',
            'filename',
            'status',
            'total_rows',
            'valid_rows',
            'invalid_rows',
            'duplicate_rows',
            'error_report',
            'created_at',
            'updated_at',
        ]


class ReviewSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source='business.business_name', read_only=True)
    brand_id = serializers.IntegerField(source='business.brand_id', read_only=True)
    brand_name = serializers.CharField(source='business.brand.brand_name', read_only=True)
    latest_response_id = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            'id',
            'external_review_id',
            'business',
            'business_name',
            'brand_id',
            'brand_name',
            'import_batch',
            'reviewer_name',
            'review_text',
            'star_rating',
            'review_date',
            'detected_language',
            'review_sentiment',
            'customer_intent',
            'analysis_details',
            'processing_status',
            'latest_response_id',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'business_name',
            'brand_id',
            'brand_name',
            'detected_language',
            'review_sentiment',
            'customer_intent',
            'analysis_details',
            'processing_status',
            'latest_response_id',
            'created_at',
            'updated_at',
        ]

    def get_latest_response_id(self, obj) -> int | None:
        latest = obj.generated_responses.order_by('-created_at').first()
        return latest.id if latest else None

    def validate_review_text(self, value: str) -> str:
        cleaned = sanitize_text(value)
        if not cleaned:
            raise serializers.ValidationError('Review text cannot be empty.')
        return cleaned

    def validate_reviewer_name(self, value: str) -> str:
        return sanitize_text(value, max_length=255) or 'Anonymous'

    def validate_external_review_id(self, value: str) -> str:
        cleaned = sanitize_text(value, max_length=150)
        if not cleaned:
            raise serializers.ValidationError('External Review ID is required.')
        return cleaned
