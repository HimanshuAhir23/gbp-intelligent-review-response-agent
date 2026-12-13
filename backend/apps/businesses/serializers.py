"""Serializers for Business / Store locations."""

from rest_framework import serializers
from apps.businesses.models import Business


class BusinessSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source='brand.brand_name', read_only=True)

    class Meta:
        model = Business
        fields = [
            'id',
            'brand',
            'brand_name',
            'business_name',
            'business_category',
            'location',
            'gbp_location_id',
            'description',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'brand_name', 'created_at', 'updated_at']
