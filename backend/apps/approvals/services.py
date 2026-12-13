"""Transactional human approval and rejection service."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.approvals.models import ApprovalLog
from apps.responses.models import GeneratedResponse, ResponseHistory


class ApprovalWorkflowError(Exception):
    """Raised when an invalid approval state transition is attempted."""


class ApprovalService:
    """Manages human approval, rejection, and audit logging inside DB transactions."""

    @classmethod
    def approve(
        cls,
        generated_response: GeneratedResponse,
        action_by: str = 'reviewer',
        comments: str = '',
    ) -> GeneratedResponse:
        with transaction.atomic():
            locked = GeneratedResponse.objects.select_for_update().get(pk=generated_response.pk)
            if locked.approval_status == 'Rejected':
                raise ApprovalWorkflowError(
                    'A rejected response cannot be approved directly. Edit or regenerate it first.'
                )
            if locked.guardrail_status == 'Blocked':
                raise ApprovalWorkflowError(
                    'This response is blocked by guardrails (e.g., unauthorized commitment). '
                    'Edit or regenerate it before approving.'
                )

            locked.approval_status = 'Approved'
            locked.approved_at = timezone.now()
            if locked.manual_publishing_status == 'Not Ready':
                locked.manual_publishing_status = 'Ready for Manual Publishing'
            locked.save(
                update_fields=['approval_status', 'approved_at', 'manual_publishing_status', 'updated_at']
            )

            latest_hist = (
                ResponseHistory.objects.filter(generated_response_record=locked)
                .order_by('-created_at')
                .first()
            )
            if latest_hist:
                latest_hist.response_status = 'Approved'
                latest_hist.save(update_fields=['response_status'])

            ApprovalLog.objects.create(
                generated_response=locked,
                action='Approved',
                action_by=action_by or 'reviewer',
                comments=comments,
            )
            return locked

    @classmethod
    def reject(
        cls,
        generated_response: GeneratedResponse,
        action_by: str = 'reviewer',
        comments: str = '',
    ) -> GeneratedResponse:
        with transaction.atomic():
            locked = GeneratedResponse.objects.select_for_update().get(pk=generated_response.pk)
            locked.approval_status = 'Rejected'
            locked.approved_at = None
            locked.manual_publishing_status = 'Not Ready'
            locked.manually_published_at = None
            locked.manually_published_by = ''
            locked.save(
                update_fields=[
                    'approval_status',
                    'approved_at',
                    'manual_publishing_status',
                    'manually_published_at',
                    'manually_published_by',
                    'updated_at',
                ]
            )

            latest_hist = (
                ResponseHistory.objects.filter(generated_response_record=locked)
                .order_by('-created_at')
                .first()
            )
            if latest_hist:
                latest_hist.response_status = 'Rejected'
                latest_hist.save(update_fields=['response_status'])

            ApprovalLog.objects.create(
                generated_response=locked,
                action='Rejected',
                action_by=action_by or 'reviewer',
                comments=comments,
            )
            return locked

    @classmethod
    def mark_manually_published(
        cls,
        generated_response: GeneratedResponse,
        action_by: str = 'reviewer',
        comments: str = '',
    ) -> GeneratedResponse:
        """Confirm manual publishing by an authorized user without altering API publishing_status."""
        with transaction.atomic():
            locked = GeneratedResponse.objects.select_for_update().get(pk=generated_response.pk)
            if locked.approval_status != 'Approved':
                raise ApprovalWorkflowError(
                    f'Cannot mark response as manually published while approval status is "{locked.approval_status}". '
                    'Only Approved responses may be manually published.'
                )
            if locked.manual_publishing_status == 'Manually Published':
                raise ApprovalWorkflowError(
                    'This response has already been confirmed as manually published.'
                )

            locked.manual_publishing_status = 'Manually Published'
            locked.manually_published_at = timezone.now()
            locked.manually_published_by = action_by or 'reviewer'
            locked.save(
                update_fields=[
                    'manual_publishing_status',
                    'manually_published_at',
                    'manually_published_by',
                    'updated_at',
                ]
            )

            latest_hist = (
                ResponseHistory.objects.filter(generated_response_record=locked)
                .order_by('-created_at')
                .first()
            )
            if latest_hist:
                latest_hist.response_status = 'Manually Published'
                latest_hist.save(update_fields=['response_status'])

            ApprovalLog.objects.create(
                generated_response=locked,
                action='Manually Published',
                action_by=action_by or 'reviewer',
                comments=comments or 'Confirmed manually published by user (not verified by Google API).',
            )
            return locked
