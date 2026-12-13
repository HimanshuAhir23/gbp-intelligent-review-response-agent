"""Excel export API views."""

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from apps.exports.services import ExcelExportService
from apps.responses.models import GeneratedResponse
from common.permissions import scope_queryset_for_user


class ExportResponsesExcelView(APIView):
    """GET /api/exports/responses/ -> Downloads .xlsx report with all required fields."""

    serializer_class = None

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    def get(self, request):
        qs = GeneratedResponse.objects.select_related('review', 'business', 'brand').order_by('-created_at')
        qs = scope_queryset_for_user(qs, request.user, brand_lookup='brand')


class ExportResponsesExcelView(APIView):
    """GET /api/exports/responses/ -> Downloads .xlsx report with all required fields."""

    def get(self, request):
        qs = GeneratedResponse.objects.select_related('review', 'business', 'brand').order_by('-created_at')
        brand_id = request.query_params.get('brand')
        business_id = request.query_params.get('business')
        approval_status = request.query_params.get('approval_status')
        guardrail_status = request.query_params.get('guardrail_status')
        sentiment = request.query_params.get('sentiment')

        if brand_id:
            qs = qs.filter(brand_id=brand_id)
        if business_id:
            qs = qs.filter(business_id=business_id)
        if approval_status:
            qs = qs.filter(approval_status=approval_status)
        if guardrail_status:
            qs = qs.filter(guardrail_status=guardrail_status)
        if sentiment:
            qs = qs.filter(sentiment=sentiment)

        content = ExcelExportService.build_workbook(qs)
        response = HttpResponse(
            content,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = 'attachment; filename="gbp_review_responses.xlsx"'
        return response
