"""Brand REST API views."""

from rest_framework import viewsets
from apps.brands.models import Brand
from apps.brands.serializers import BrandSerializer
from common.permissions import scope_queryset_for_user


class BrandViewSet(viewsets.ModelViewSet):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    search_fields = ['brand_name', 'communication_tone']
    ordering_fields = ['brand_name', 'created_at']

    def get_queryset(self):
        return scope_queryset_for_user(super().get_queryset(), self.request.user, brand_lookup='')

    def perform_create(self, serializer):
        brand = serializer.save()
        if self.request.user and self.request.user.is_authenticated:
            brand.members.add(self.request.user)
