"""Brand REST API views."""

from rest_framework import viewsets
from apps.brands.models import Brand
from apps.brands.serializers import BrandSerializer


class BrandViewSet(viewsets.ModelViewSet):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    search_fields = ['brand_name', 'communication_tone']
    ordering_fields = ['brand_name', 'created_at']
