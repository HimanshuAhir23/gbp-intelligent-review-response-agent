"""Google Business Profile publishing adapter with strict credential & approval checks."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import timedelta

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.brands.models import Brand
from apps.publishing.models import BrandGBPCredential, PublishingAttempt
from apps.responses.models import GeneratedResponse
from services.publishing.crypto import TokenCipher
from services.publishing.oauth import GoogleOAuthError, GoogleOAuthService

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
    def is_configured(cls, brand: Brand | None = None) -> bool:
        if not settings.GBP_PUBLISHING_ENABLED:
            return False
        if brand is not None:
            cred = BrandGBPCredential.objects.filter(brand=brand, status='Active').first()
            if cred and (cred.encrypted_access_token or cred.encrypted_refresh_token):
                return True
        has_token = bool(settings.GBP_OAUTH_ACCESS_TOKEN)
        has_oauth_refresh = bool(
            settings.GBP_CLIENT_ID and settings.GBP_CLIENT_SECRET and settings.GBP_REFRESH_TOKEN
        )
        return has_token or has_oauth_refresh

    @classmethod
    def _get_access_token(cls, brand: Brand | None = None) -> tuple[str, BrandGBPCredential | None]:
        # 1. Prefer per-brand encrypted OAuth credential
        if brand is not None:
            cred = BrandGBPCredential.objects.filter(brand=brand, status='Active').first()
            if cred is not None:
                needs_refresh = (
                    not cred.encrypted_access_token
                    or cred.token_expires_at is None
                    or cred.token_expires_at <= timezone.now() + timedelta(seconds=60)
                )
                if needs_refresh and cred.encrypted_refresh_token:
                    return GoogleOAuthService.refresh_brand_credential(cred), cred
                if cred.encrypted_access_token:
                    return TokenCipher.decrypt(cred.encrypted_access_token), cred

        # 2. Fallback to .env OAuth credentials
        if settings.GBP_OAUTH_ACCESS_TOKEN:
            return settings.GBP_OAUTH_ACCESS_TOKEN, None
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
        return token, None

    @staticmethod
    def _normalize_v1alpha_location(raw_location_id: str) -> str:
        """Normalize account/location strings to v1alpha format: locations/{locationId}."""
        cleaned = (raw_location_id or '').strip().strip('/')
        if not cleaned:
            return ''
        if 'locations/' in cleaned:
            idx = cleaned.rfind('locations/')
            return cleaned[idx:]
        return f'locations/{cleaned}'

    @staticmethod
    def _request_with_retry(
        method: str,
        url: str,
        access_token: str,
        json_body: dict | None = None,
        params: dict | None = None,
    ) -> requests.Response:
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                api_resp = requests.request(
                    method=method,
                    url=url,
                    headers={
                        'Authorization': f'Bearer {access_token}',
                        'Content-Type': 'application/json',
                    },
                    params=params,
                    json=json_body,
                    timeout=20,
                )
                if api_resp.status_code >= 500 and attempt == 0:
                    time.sleep(0.5)
                    continue
                return api_resp
            except requests.RequestException as exc:
                last_exc = exc
                if attempt == 0:
                    time.sleep(0.5)
                    continue
                raise
        raise RuntimeError(f'GBP request failed: {last_exc}')

    @classmethod
    def publish(cls, generated_response: GeneratedResponse) -> PublishingResult:
        with transaction.atomic():
            locked = GeneratedResponse.objects.select_for_update().select_related(
                'business', 'brand', 'review'
            ).get(pk=generated_response.pk)

            if locked.approval_status != 'Approved':
                raise PublishingPermissionError(
                    f'Cannot publish response with approval status "{locked.approval_status}". '
                    'Only Approved responses may be published.'
                )

            # Duplicate publishing prevention
            if locked.publishing_status == 'Published':
                return PublishingResult(
                    success=True,
                    status='Published',
                    message='Response was already published to Google Business Profile.',
                )

            if not cls.is_configured(brand=locked.brand):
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

            location_path = cls._normalize_v1alpha_location(locked.business.gbp_location_id)
            review_id = (locked.review.external_review_id or '').strip()
            if not location_path or not review_id:
                err_msg = 'Missing GBP location ID or external review ID.'
                locked.publishing_status = 'Failed'
                locked.error_details = err_msg
                locked.save(update_fields=['publishing_status', 'error_details', 'updated_at'])
                PublishingAttempt.objects.create(
                    generated_response=locked, status='Failed', error_message=err_msg
                )
                return PublishingResult(success=False, status='Failed', message=err_msg)

            try:
                access_token, cred = cls._get_access_token(brand=locked.brand)
                review_url = f'https://businessprofilereviews.googleapis.com/v1alpha/{location_path}/reviews/{review_id}'
                reply_url = f'{review_url}/reply'
                api_resp = cls._request_with_retry(
                    'PATCH',
                    reply_url,
                    access_token,
                    json_body={'comment': locked.generated_response},
                    params={'updateMask': 'comment'},
                )

                # If access token was rejected with 401 and we have a brand refresh token, refresh once and retry
                if api_resp.status_code == 401 and cred is not None and cred.encrypted_refresh_token:
                    access_token = GoogleOAuthService.refresh_brand_credential(cred)
                    api_resp = cls._request_with_retry(
                        'PATCH',
                        reply_url,
                        access_token,
                        json_body={'comment': locked.generated_response},
                        params={'updateMask': 'comment'},
                    )

                if api_resp.status_code in (401, 403) and cred is not None:
                    cred.status = 'Revoked'
                    cred.last_error = f'GBP API returned HTTP {api_resp.status_code}.'
                    cred.save(update_fields=['status', 'last_error', 'updated_at'])

                api_resp.raise_for_status()
                payload = api_resp.json() if api_resp.content else {}
                reply_id = str(payload.get('updateTime', ''))

                # Verify moderation state via reviews.get (updateReply does not return reviewReplyState)
                moderation_state = ''
                try:
                    get_resp = cls._request_with_retry('GET', review_url, access_token)
                    if get_resp.status_code == 200 and get_resp.content:
                        rev_data = get_resp.json()
                        reply_obj = rev_data.get('reviewReply') or {}
                        moderation_state = str(
                            reply_obj.get('reviewReplyState')
                            or rev_data.get('reviewReplyState')
                            or ''
                        )
                except Exception as mod_exc:
                    logger.warning('Unable to verify GBP moderation state via reviews.get: %s', mod_exc)

                if 'REJECT' in moderation_state.upper() or 'VIOLAT' in moderation_state.upper():
                    err_msg = f'GBP reply rejected by moderation ({moderation_state}).'
                    locked.publishing_status = 'Failed'
                    locked.error_details = err_msg
                    locked.save(update_fields=['publishing_status', 'error_details', 'updated_at'])
                    PublishingAttempt.objects.create(
                        generated_response=locked,
                        status='Failed',
                        external_reply_id=reply_id,
                        error_message=err_msg,
                    )
                    return PublishingResult(success=False, status='Failed', message=err_msg)

                locked.publishing_status = 'Published'
                locked.published_at = timezone.now()
                locked.error_details = f'Moderation state: {moderation_state}' if moderation_state else ''
                locked.save(
                    update_fields=['publishing_status', 'published_at', 'error_details', 'updated_at']
                )

                PublishingAttempt.objects.create(
                    generated_response=locked,
                    status='Published',
                    external_reply_id=reply_id,
                    error_message=f'Moderation state: {moderation_state}' if moderation_state else '',
                )
                msg = 'Response submitted to Google Business Profile.'
                if moderation_state:
                    msg = f'{msg} Moderation state: {moderation_state}.'
                return PublishingResult(
                    success=True,
                    status='Published',
                    message=msg,
                    external_reply_id=reply_id,
                )
            except GoogleOAuthError as exc:
                err_msg = f'GBP OAuth error: {exc}'
                logger.error(err_msg)
                locked.publishing_status = 'Failed'
                locked.error_details = err_msg
                locked.save(update_fields=['publishing_status', 'error_details', 'updated_at'])
                PublishingAttempt.objects.create(
                    generated_response=locked, status='Failed', error_message=err_msg
                )
                return PublishingResult(success=False, status='Failed', message=err_msg)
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
