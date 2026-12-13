"""Business REST API views."""

from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from apps.businesses.models import Business
from apps.businesses.serializers import BusinessSerializer
from common.permissions import scope_queryset_for_user, user_can_access_brand


class BusinessViewSet(viewsets.ModelViewSet):
    queryset = Business.objects.select_related('brand').all()
    serializer_class = BusinessSerializer
    filterset_fields = ['brand', 'business_category']
    search_fields = ['business_name', 'gbp_location_id', 'location', 'brand__brand_name']
    ordering_fields = ['business_name', 'created_at']

    def get_queryset(self):
        return scope_queryset_for_user(super().get_queryset(), self.request.user, brand_lookup='brand')

    def perform_create(self, serializer):
        brand = serializer.validated_data['brand']
        if not user_can_access_brand(self.request.user, brand):
            raise PermissionDenied('You do not have access to this brand.')
        serializer.save()
