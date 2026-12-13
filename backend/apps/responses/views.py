"""REST API views for response generation, uniqueness, guardrails, approvals, publishing, history, and dashboard."""

from __future__ import annotations

import logging
import threading
import uuid

from django.conf import settings
from django.db.models import Count
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.approvals.services import ApprovalService, ApprovalWorkflowError
from apps.businesses.models import Business
from apps.publishing.models import PublishingAttempt
from apps.responses.models import (
    BulkGenerationJob,
    GeneratedResponse,
    ResponseHistory,
    UniquenessConfig,
)
from apps.responses.serializers import (
    BulkGenerationJobSerializer,
    GeneratedResponseSerializer,
    GuardrailFlagSerializer,
    PublishingAttemptSerializer,
    ResponseHistorySerializer,
    UniquenessConfigSerializer,
)
from apps.responses.tasks import bulk_generate_responses_task
from apps.reviews.models import Review
from common.sanitization import sanitize_text
from services.publishing.adapter import (
    GoogleBusinessProfilePublisher,
    PublishingPermissionError,
)
from services.response_generation.generator import ResponseGenerationService
from services.uniqueness.engine import UniquenessEngine

logger = logging.getLogger(__name__)


class GeneratedResponseViewSet(viewsets.ModelViewSet):
    queryset = GeneratedResponse.objects.select_related(
        'review', 'business', 'brand'
    ).prefetch_related('guardrail_flags', 'approval_logs').all()
    serializer_class = GeneratedResponseSerializer
    filterset_fields = [
        'brand',
        'business',
        'sentiment',
        'guardrail_status',
        'approval_status',
        'publishing_status',
        'requires_manual_review',
        'response_language',
    ]
    search_fields = [
        'review__external_review_id',
        'review__review_text',
        'generated_response',
        'business__business_name',
        'brand__brand_name',
    ]
    ordering_fields = ['created_at', 'uniqueness_score', 'maximum_similarity']

    @action(detail=False, methods=['post'], url_path='generate')
    def generate(self, request):
        """Generate an AI response for an existing review or an inline single review."""
        review_id = request.data.get('review_id')
        target_language = request.data.get('target_language') or None
        tone_override = request.data.get('tone_override') or None

        if review_id:
            try:
                review = Review.objects.select_related('business', 'business__brand').get(pk=review_id)
            except Review.DoesNotExist:
                return Response({'error': 'Review not found.'}, status=status.HTTP_404_NOT_FOUND)
        else:
            business_id = request.data.get('business_id')
            review_text = sanitize_text(request.data.get('review_text', ''))
            star_rating = request.data.get('star_rating')
            reviewer_name = sanitize_text(request.data.get('reviewer_name', 'Anonymous'), max_length=255) or 'Anonymous'
            ext_id = sanitize_text(request.data.get('external_review_id', ''), max_length=150)

            if not business_id or not review_text or star_rating is None:
                return Response(
                    {'error': 'Provide review_id OR (business_id, review_text, star_rating).'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                business = Business.objects.select_related('brand').get(pk=business_id)
            except Business.DoesNotExist:
                return Response({'error': 'Business not found.'}, status=status.HTTP_404_NOT_FOUND)

            try:
                rating_int = int(star_rating)
                if rating_int < 1 or rating_int > 5:
                    raise ValueError()
            except (ValueError, TypeError):
                return Response(
                    {'error': 'star_rating must be an integer between 1 and 5.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not ext_id:
                ext_id = f'REV-{uuid.uuid4().hex[:10].upper()}'

            review, _ = Review.objects.get_or_create(
                external_review_id=ext_id,
                defaults={
                    'business': business,
                    'reviewer_name': reviewer_name,
                    'review_text': review_text,
                    'star_rating': rating_int,
                    'review_date': timezone.now(),
                },
            )

        generated = ResponseGenerationService.generate_for_review(
            review=review,
            target_language=target_language,
            tone_override=tone_override,
        )
        serializer = self.get_serializer(generated)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'], url_path='bulk-generate')
    def bulk_generate(self, request):
        """Dispatch asynchronous bulk response generation via Celery."""
        review_ids = request.data.get('review_ids')
        batch_id = request.data.get('batch_id')
        target_language = request.data.get('target_language') or None
        tone_override = request.data.get('tone_override') or None
        skip_existing = bool(request.data.get('skip_existing', True))

        if review_ids:
            qs = Review.objects.filter(pk__in=review_ids)
        elif batch_id:
            qs = Review.objects.filter(import_batch_id=batch_id)
        else:
            qs = Review.objects.filter(processing_status='Pending')

        target_ids = list(qs.values_list('id', flat=True))
        if not target_ids:
            return Response(
                {'error': 'No matching reviews found for bulk generation.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        job = BulkGenerationJob.objects.create(
            status='Pending',
            total_reviews=len(target_ids),
        )

        if settings.CELERY_TASK_ALWAYS_EAGER:
            bulk_generate_responses_task.apply(
                args=[job.id, target_ids, target_language, tone_override, skip_existing]
            )
        else:
            try:
                bulk_generate_responses_task.delay(
                    job.id, target_ids, target_language, tone_override, skip_existing
                )
            except Exception as exc:
                logger.warning('Celery broker unavailable (%s); running bulk job in background thread.', exc)
                t = threading.Thread(
                    target=bulk_generate_responses_task.apply,
                    kwargs={
                        'args': [job.id, target_ids, target_language, tone_override, skip_existing]
                    },
                    daemon=True,
                )
                t.start()

        job.refresh_from_db()
        return Response(BulkGenerationJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=False, methods=['get'], url_path='bulk-jobs')
    def list_bulk_jobs(self, request):
        jobs = BulkGenerationJob.objects.all()[:30]
        return Response(BulkGenerationJobSerializer(jobs, many=True).data)

    @action(detail=False, methods=['get'], url_path=r'bulk-jobs/(?P<job_id>\d+)')
    def retrieve_bulk_job(self, request, job_id=None):
        try:
            job = BulkGenerationJob.objects.get(pk=job_id)
        except BulkGenerationJob.DoesNotExist:
            return Response({'error': 'Bulk job not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(BulkGenerationJobSerializer(job).data)

    @action(detail=True, methods=['post'], url_path='regenerate')
    def regenerate(self, request, pk=None):
        instance = self.get_object()
        new_resp = ResponseGenerationService.regenerate(
            generated_response=instance,
            action_by=request.data.get('action_by', 'reviewer'),
            comments=request.data.get('comments', ''),
            target_language=request.data.get('target_language') or None,
            tone_override=request.data.get('tone_override') or None,
        )
        return Response(self.get_serializer(new_resp).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['put', 'patch'], url_path='edit')
    def edit_response(self, request, pk=None):
        instance = self.get_object()
        new_text = request.data.get('generated_response', '')
        try:
            updated = ResponseGenerationService.recheck_after_manual_edit(
                generated_response=instance,
                new_text=new_text,
                action_by=request.data.get('action_by', 'reviewer'),
                comments=request.data.get('comments', ''),
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=['get'], url_path='uniqueness')
    def uniqueness_details(self, request, pk=None):
        instance = self.get_object()
        config = UniquenessConfig.get_active()
        result = UniquenessEngine.evaluate(
            candidate_text=instance.generated_response,
            brand=instance.brand,
            business=instance.business,
            exclude_generated_response_id=instance.pk,
            config=config,
        )
        return Response({
            'response_id': instance.pk,
            'maximum_similarity': result.maximum_similarity,
            'uniqueness_score': result.uniqueness_score,
            'similarity_level': result.similarity_level,
            'exceeds_threshold': result.exceeds_threshold,
            'threshold_used': result.threshold_used,
            'comparison_scope': result.comparison_scope,
            'compared_history_count': result.compared_count,
            'most_similar_response': result.most_similar_response,
            'formula': 'Uniqueness Score = (1 - Maximum Similarity) × 100',
        })

    @action(detail=True, methods=['get'], url_path='guardrails')
    def guardrail_details(self, request, pk=None):
        instance = self.get_object()
        flags = instance.guardrail_flags.all()
        return Response({
            'response_id': instance.pk,
            'guardrail_status': instance.guardrail_status,
            'requires_manual_review': instance.requires_manual_review,
            'manual_review_reason': instance.manual_review_reason,
            'flags': GuardrailFlagSerializer(flags, many=True).data,
        })

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        instance = self.get_object()
        try:
            updated = ApprovalService.approve(
                instance,
                action_by=request.data.get('action_by', 'reviewer'),
                comments=request.data.get('comments', ''),
            )
        except ApprovalWorkflowError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=['post'], url_path='reject')
    def reject(self, request, pk=None):
        instance = self.get_object()
        updated = ApprovalService.reject(
            instance,
            action_by=request.data.get('action_by', 'reviewer'),
            comments=request.data.get('comments', ''),
        )
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=['post'], url_path='publish')
    def publish(self, request, pk=None):
        instance = self.get_object()
        try:
            result = GoogleBusinessProfilePublisher.publish(instance)
        except PublishingPermissionError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        instance.refresh_from_db()
        return Response(
            {
                'published': result.success,
                'publishing_status': result.status,
                'message': result.message,
                'response': self.get_serializer(instance).data,
            },
            status=status.HTTP_200_OK if result.success else status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    @action(detail=True, methods=['get'], url_path='publishing-status')
    def publishing_status(self, request, pk=None):
        instance = self.get_object()
        attempts = PublishingAttempt.objects.filter(generated_response=instance)
        return Response({
            'response_id': instance.pk,
            'publishing_status': instance.publishing_status,
            'published_at': instance.published_at,
            'error_details': instance.error_details,
            'integration_configured': GoogleBusinessProfilePublisher.is_configured(),
            'attempts': PublishingAttemptSerializer(attempts, many=True).data,
        })

    @action(detail=False, methods=['get'], url_path='history')
    def response_history(self, request):
        qs = ResponseHistory.objects.select_related('brand', 'business', 'review').all()
        brand_id = request.query_params.get('brand')
        business_id = request.query_params.get('business')
        resp_status = request.query_params.get('response_status')
        if brand_id:
            qs = qs.filter(brand_id=brand_id)
        if business_id:
            qs = qs.filter(business_id=business_id)
        if resp_status:
            qs = qs.filter(response_status=resp_status)

        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = ResponseHistorySerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        return Response(ResponseHistorySerializer(qs, many=True).data)


class UniquenessConfigView(APIView):
    """GET and PUT global Semantic Uniqueness Engine configuration."""

    def get(self, request):
        config = UniquenessConfig.get_active()
        return Response(UniquenessConfigSerializer(config).data)

    def put(self, request):
        config = UniquenessConfig.get_active()
        serializer = UniquenessConfigSerializer(config, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class DashboardMetricsView(APIView):
    """Returns real-time aggregated metrics from the database for the SaaS Dashboard."""

    def get(self, request):
        total_reviews = Review.objects.count()
        total_responses = GeneratedResponse.objects.count()
        pending_approval = GeneratedResponse.objects.filter(approval_status='Pending').count()
        approved_responses = GeneratedResponse.objects.filter(approval_status='Approved').count()
        rejected_responses = GeneratedResponse.objects.filter(approval_status='Rejected').count()
        published_responses = GeneratedResponse.objects.filter(publishing_status='Published').count()
        flagged_responses = GeneratedResponse.objects.filter(requires_manual_review=True).count()

        sentiment_counts = dict(
            Review.objects.values_list('review_sentiment').annotate(total=Count('id'))
        )
        sentiment_distribution = [
            {'name': name, 'value': sentiment_counts.get(name, 0)}
            for name in ('Positive', 'Negative', 'Neutral', 'Mixed')
        ]

        recent = GeneratedResponse.objects.select_related('review', 'business', 'brand').order_by('-created_at')[:8]
        recent_activity = [
            {
                'id': r.id,
                'external_review_id': r.review.external_review_id,
                'business_name': r.business.business_name,
                'brand_name': r.brand.brand_name,
                'sentiment': r.sentiment,
                'uniqueness_score': r.uniqueness_score,
                'guardrail_status': r.guardrail_status,
                'approval_status': r.approval_status,
                'publishing_status': r.publishing_status,
                'created_at': r.created_at,
            }
            for r in recent
        ]

        return Response({
            'total_reviews': total_reviews,
            'total_responses': total_responses,
            'pending_approval': pending_approval,
            'approved_responses': approved_responses,
            'rejected_responses': rejected_responses,
            'published_responses': published_responses,
            'flagged_responses': flagged_responses,
            'sentiment_distribution': sentiment_distribution,
            'recent_activity': recent_activity,
            'gbp_publishing_configured': GoogleBusinessProfilePublisher.is_configured(),
        })
