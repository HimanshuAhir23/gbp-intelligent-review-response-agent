"""Google Business Profile publishing adapter with strict credential & approval checks."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.publishing.models import PublishingAttempt
from apps.responses.models import GeneratedResponse

logger = logging.getLogger(__name__)


class PublishingPermissionError(Exception):
    """Raised when attempting to publish an unapproved or rejected response."""


@dataclass
class PublishingResult:
    success: bool
    status: str
    message: str
    external_reply_id: str = ''


class GoogleBusinessProfilePublisher:
    """Publishes approved responses to GBP only when valid OAuth credentials are configured."""

    @classmethod
    def is_configured(cls) -> bool:
        if not settings.GBP_PUBLISHING_ENABLED:
            return False
        has_token = bool(settings.GBP_OAUTH_ACCESS_TOKEN)
        has_oauth_refresh = bool(
            settings.GBP_CLIENT_ID and settings.GBP_CLIENT_SECRET and settings.GBP_REFRESH_TOKEN
        )
        return has_token or has_oauth_refresh

    @classmethod
    def _get_access_token(cls) -> str:
        if settings.GBP_OAUTH_ACCESS_TOKEN:
            return settings.GBP_OAUTH_ACCESS_TOKEN
        # Exchange refresh token via official Google OAuth endpoint
        resp = requests.post(
            'https://oauth2.googleapis.com/token',
            data={
                'client_id': settings.GBP_CLIENT_ID,
                'client_secret': settings.GBP_CLIENT_SECRET,
                'refresh_token': settings.GBP_REFRESH_TOKEN,
                'grant_type': 'refresh_token',
            },
            timeout=15,
        )
        resp.raise_for_status()
        token = resp.json().get('access_token', '')
        if not token:
            raise RuntimeError('Google OAuth token exchange returned no access_token.')
        return token

    @classmethod
    def publish(cls, generated_response: GeneratedResponse) -> PublishingResult:
        with transaction.atomic():
            locked = GeneratedResponse.objects.select_for_update().select_related(
                'business', 'review'
            ).get(pk=generated_response.pk)

            if locked.approval_status != 'Approved':
                raise PublishingPermissionError(
                    f'Cannot publish response with approval status "{locked.approval_status}". '
                    'Only Approved responses may be published.'
                )

            if not cls.is_configured():
                msg = (
                    'Google Business Profile publishing integration is not configured '
                    '(missing GBP_PUBLISHING_ENABLED or OAuth credentials). '
                    'Copy the approved response and post it manually.'
                )
                locked.publishing_status = 'Not Configured'
                locked.error_details = msg
                locked.save(update_fields=['publishing_status', 'error_details', 'updated_at'])

                PublishingAttempt.objects.create(
                    generated_response=locked,
                    status='Not Configured',
                    error_message=msg,
                )
                return PublishingResult(success=False, status='Not Configured', message=msg)

            location_id = locked.business.gbp_location_id
            review_id = locked.review.external_review_id
            try:
                access_token = cls._get_access_token()
                url = f'https://mybusiness.googleapis.com/v4/{location_id}/reviews/{review_id}/reply'
                api_resp = requests.put(
                    url,
                    headers={
                        'Authorization': f'Bearer {access_token}',
                        'Content-Type': 'application/json',
                    },
                    json={'comment': locked.generated_response},
                    timeout=20,
                )
                api_resp.raise_for_status()
                payload = api_resp.json() if api_resp.content else {}
                reply_id = str(payload.get('updateTime', ''))

                locked.publishing_status = 'Published'
                locked.published_at = timezone.now()
                locked.error_details = ''
                locked.save(
                    update_fields=['publishing_status', 'published_at', 'error_details', 'updated_at']
                )

                PublishingAttempt.objects.create(
                    generated_response=locked,
                    status='Published',
                    external_reply_id=reply_id,
                )
                return PublishingResult(
                    success=True,
                    status='Published',
                    message='Response published to Google Business Profile.',
                    external_reply_id=reply_id,
                )
            except Exception as exc:
                err_msg = f'GBP API publishing failed: {exc}'
                logger.error(err_msg)
                locked.publishing_status = 'Failed'
                locked.error_details = err_msg
                locked.save(update_fields=['publishing_status', 'error_details', 'updated_at'])

                PublishingAttempt.objects.create(
                    generated_response=locked,
                    status='Failed',
                    error_message=err_msg,
                )
                return PublishingResult(success=False, status='Failed', message=err_msg)
