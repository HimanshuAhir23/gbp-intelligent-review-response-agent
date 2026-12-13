"""Serializers for Brand configuration."""

from rest_framework import serializers
from apps.brands.models import Brand


class BrandSerializer(serializers.ModelSerializer):
    business_count = serializers.IntegerField(source='businesses.count', read_only=True)

    class Meta:
        model = Brand
        fields = [
            'id',
            'brand_name',
            'communication_tone',
            'brand_guidelines',
            'preferred_language',
            'vocabulary_preferences',
            'prohibited_phrases',
            'business_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'business_count', 'created_at', 'updated_at']
