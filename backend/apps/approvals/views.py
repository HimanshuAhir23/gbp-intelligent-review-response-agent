"""Approval queue and audit log API views."""

from rest_framework.generics import ListAPIView
from apps.approvals.models import ApprovalLog
from apps.responses.models import GeneratedResponse
from apps.responses.serializers import ApprovalLogSerializer, GeneratedResponseSerializer
from common.permissions import scope_queryset_for_user


class PendingApprovalsView(ListAPIView):
    serializer_class = GeneratedResponseSerializer

    def get_queryset(self):
        qs = (
            GeneratedResponse.objects.filter(approval_status='Pending')
            .select_related('review', 'business', 'brand')
            .prefetch_related('guardrail_flags', 'approval_logs')
            .order_by('-requires_manual_review', '-created_at')
        )
        qs = scope_queryset_for_user(qs, self.request.user, brand_lookup='brand')
        brand = self.request.query_params.get('brand')
        business = self.request.query_params.get('business')
        if brand:
            qs = qs.filter(brand_id=brand)
        if business:
            qs = qs.filter(business_id=business)
        return qs


class ApprovalLogListView(ListAPIView):
    queryset = ApprovalLog.objects.select_related('generated_response').all()
    serializer_class = ApprovalLogSerializer

    def get_queryset(self):
        return scope_queryset_for_user(
            super().get_queryset(), self.request.user, brand_lookup='generated_response__brand'
        )
