"""Business REST API views."""

from rest_framework import viewsets
from apps.businesses.models import Business
from apps.businesses.serializers import BusinessSerializer


class BusinessViewSet(viewsets.ModelViewSet):
    queryset = Business.objects.select_related('brand').all()
    serializer_class = BusinessSerializer
    filterset_fields = ['brand', 'business_category']
    search_fields = ['business_name', 'gbp_location_id', 'location', 'brand__brand_name']
    ordering_fields = ['business_name', 'created_at']
