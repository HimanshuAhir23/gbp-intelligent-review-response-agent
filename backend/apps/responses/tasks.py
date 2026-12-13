"""Celery background tasks for bulk AI response generation."""

from __future__ import annotations

import logging
from celery import shared_task
from django.db import transaction

from apps.responses.models import BulkGenerationJob, GeneratedResponse
from apps.reviews.models import Review
from services.response_generation.generator import ResponseGenerationService

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def bulk_generate_responses_task(
    self,
    job_id: int,
    review_ids: list[int],
    target_language: str | None = None,
    tone_override: str | None = None,
    skip_existing: bool = True,
):
    """Process a batch of reviews asynchronously, tracking progress and errors."""
    job = BulkGenerationJob.objects.get(pk=job_id)
    job.status = 'Processing'
    job.save(update_fields=['status', 'updated_at'])

    processed = 0
    success = 0
    failed = 0
    errors: list[dict] = []

    for rid in review_ids:
        try:
            review = Review.objects.select_related('business', 'business__brand').get(pk=rid)
            if skip_existing and GeneratedResponse.objects.filter(review=review).exists():
                processed += 1
                success += 1
                continue

            ResponseGenerationService.generate_for_review(
                review=review,
                target_language=target_language,
                tone_override=tone_override,
            )
            processed += 1
            success += 1
        except Exception as exc:
            logger.exception('Bulk generation failed for review %s', rid)
            processed += 1
            failed += 1
            errors.append({'review_id': rid, 'error': str(exc)})
            Review.objects.filter(pk=rid).update(processing_status='Failed')

        with transaction.atomic():
            BulkGenerationJob.objects.filter(pk=job_id).update(
                processed_count=processed,
                success_count=success,
                failed_count=failed,
                error_details=errors,
            )

    if failed == 0:
        final_status = 'Completed'
    elif success > 0:
        final_status = 'Partial'
    else:
        final_status = 'Failed'

    job.refresh_from_db()
    job.status = final_status
    job.processed_count = processed
    job.success_count = success
    job.failed_count = failed
    job.error_details = errors
    job.save()
    return {
        'job_id': job_id,
        'status': final_status,
        'processed': processed,
        'success': success,
        'failed': failed,
    }
