"""Review REST API views including Excel bulk upload."""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.imports.models import ImportBatch
from apps.imports.services import ExcelImportService, ExcelValidationError
from apps.reviews.models import Review
from apps.reviews.serializers import ImportBatchSerializer, ReviewSerializer
from common.permissions import scope_queryset_for_user, user_can_access_brand


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.select_related('business', 'business__brand').all()
    serializer_class = ReviewSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filterset_fields = [
        'business',
        'business__brand',
        'review_sentiment',
        'detected_language',
        'processing_status',
        'star_rating',
    ]
    search_fields = ['external_review_id', 'review_text', 'reviewer_name', 'business__business_name']
    ordering_fields = ['review_date', 'star_rating', 'created_at']

    def get_queryset(self):
        return scope_queryset_for_user(
            super().get_queryset(), self.request.user, brand_lookup='business__brand'
        )

    def perform_create(self, serializer):
        business = serializer.validated_data['business']
        if not user_can_access_brand(self.request.user, business.brand):
            raise PermissionDenied('You do not have access to this business.')
        serializer.save()

    @action(detail=False, methods=['post'], url_path='import')
    def import_excel(self, request):
        """Upload an .xlsx or .xls file of customer reviews."""
        uploaded_file = request.FILES.get('file')
        if not uploaded_file:
            return Response(
                {'error': 'No file uploaded. Provide multipart form field "file".'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            batch = ExcelImportService.import_file(uploaded_file)
        except ExcelValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        serializer = ImportBatchSerializer(batch)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'], url_path='batches')
    def list_batches(self, request):
        """List recent Excel import batches and their validation summaries."""
        batches = ImportBatch.objects.all()[:50]
        serializer = ImportBatchSerializer(batches, many=True)
        return Response(serializer.data)
