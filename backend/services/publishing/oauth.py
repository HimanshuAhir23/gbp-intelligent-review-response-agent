"""Interactive Google OAuth 2.0 flow for Google Business Profile publishing."""

from __future__ import annotations

import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlparse

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.brands.models import Brand
from apps.publishing.models import BrandGBPCredential, OAuthStateToken
from services.publishing.crypto import TokenCipher

logger = logging.getLogger(__name__)

GOOGLE_AUTH_ENDPOINT = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN_ENDPOINT = 'https://oauth2.googleapis.com/token'
REQUIRED_GBP_SCOPE = 'https://www.googleapis.com/auth/business.manage'


class GoogleOAuthError(Exception):
    """Raised when OAuth configuration, state validation, or token exchange fails."""


class GoogleOAuthService:
    """Manages interactive OAuth2 consent, callback state validation, and token refresh."""

    @staticmethod
    def validate_redirect_uri(redirect_uri: str | None) -> str:
        uri = (redirect_uri or settings.GBP_OAUTH_REDIRECT_URI).strip()
        if not uri:
            raise GoogleOAuthError('Redirect URI is not configured.')
        allowed = getattr(settings, 'GBP_ALLOWED_REDIRECT_URIS', [])
        if uri not in allowed:
            raise GoogleOAuthError('Redirect URI is not in GBP_ALLOWED_REDIRECT_URIS.')
        parsed = urlparse(uri)
        if not settings.DEBUG and parsed.scheme != 'https' and parsed.hostname not in ('127.0.0.1', 'localhost'):
            raise GoogleOAuthError('HTTPS redirect URI is required in production.')
        return uri

    @classmethod
    def create_authorization_url(
        cls,
        brand: Brand,
        created_by: str,
        redirect_uri: str | None = None,
    ) -> dict[str, str]:
        if not settings.GBP_CLIENT_ID or not settings.GBP_CLIENT_SECRET:
            raise GoogleOAuthError('GBP_CLIENT_ID and GBP_CLIENT_SECRET must be configured.')

        validated_uri = cls.validate_redirect_uri(redirect_uri)
        state = secrets.token_urlsafe(32)
        expires_at = timezone.now() + timedelta(minutes=10)

        OAuthStateToken.objects.create(
            state=state,
            brand=brand,
            redirect_uri=validated_uri,
            created_by=created_by,
            expires_at=expires_at,
        )

        params = {
            'client_id': settings.GBP_CLIENT_ID,
            'redirect_uri': validated_uri,
            'response_type': 'code',
            'scope': REQUIRED_GBP_SCOPE,
            'access_type': 'offline',
            'prompt': 'consent',
            'include_granted_scopes': 'true',
            'state': state,
        }
        return {
            'authorization_url': f'{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}',
            'expires_at': expires_at.isoformat(),
        }

    @classmethod
    def handle_callback(
        cls,
        state: str,
        code: str = '',
        error: str = '',
    ) -> BrandGBPCredential:
        if not state:
            raise GoogleOAuthError('Missing OAuth state parameter.')

        with transaction.atomic():
            state_obj = (
                OAuthStateToken.objects.select_for_update()
                .select_related('brand')
                .filter(state=state)
                .first()
            )
            if state_obj is None:
                raise GoogleOAuthError('Invalid OAuth state parameter.')
            if state_obj.consumed:
                raise GoogleOAuthError('OAuth state has already been consumed (replay rejected).')
            if state_obj.expires_at <= timezone.now():
                state_obj.consumed = True
                state_obj.save(update_fields=['consumed'])
                raise GoogleOAuthError('OAuth state has expired.')

            state_obj.consumed = True
            state_obj.save(update_fields=['consumed'])

        if error:
            raise GoogleOAuthError(f'Google OAuth consent failed: {error}')
        if not code:
            raise GoogleOAuthError('Missing authorization code in OAuth callback.')
        if not settings.GBP_CLIENT_ID or not settings.GBP_CLIENT_SECRET:
            raise GoogleOAuthError('GBP_CLIENT_ID and GBP_CLIENT_SECRET must be configured.')

        resp = requests.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                'code': code,
                'client_id': settings.GBP_CLIENT_ID,
                'client_secret': settings.GBP_CLIENT_SECRET,
                'redirect_uri': state_obj.redirect_uri,
                'grant_type': 'authorization_code',
            },
            timeout=15,
        )
        if resp.status_code >= 400:
            err_detail = ''
            try:
                err_json = resp.json()
                err_detail = err_json.get('error_description') or err_json.get('error') or ''
            except Exception:
                err_detail = f'HTTP {resp.status_code}'
            raise GoogleOAuthError(f'Authorization code exchange failed: {err_detail}')

        payload = resp.json()
        access_token = payload.get('access_token', '')
        refresh_token = payload.get('refresh_token', '')
        expires_in = int(payload.get('expires_in', 3600) or 3600)
        scope_str = payload.get('scope', '')
        granted_scopes = [s for s in scope_str.split() if s] if scope_str else [REQUIRED_GBP_SCOPE]

        if not access_token:
            raise GoogleOAuthError('Google token response did not include an access_token.')
        if scope_str and REQUIRED_GBP_SCOPE not in granted_scopes:
            raise GoogleOAuthError(f'Required scope {REQUIRED_GBP_SCOPE} was not granted.')

        encrypted_access = TokenCipher.encrypt(access_token)
        encrypted_refresh = TokenCipher.encrypt(refresh_token) if refresh_token else ''

        cred, created = BrandGBPCredential.objects.get_or_create(
            brand=state_obj.brand,
            defaults={
                'encrypted_access_token': encrypted_access,
                'encrypted_refresh_token': encrypted_refresh,
                'token_expires_at': timezone.now() + timedelta(seconds=expires_in),
                'granted_scopes': granted_scopes,
                'status': 'Active',
                'last_error': '',
                'connected_by': state_obj.created_by,
            },
        )
        if not created:
            cred.encrypted_access_token = encrypted_access
            if encrypted_refresh:
                cred.encrypted_refresh_token = encrypted_refresh
            cred.token_expires_at = timezone.now() + timedelta(seconds=expires_in)
            cred.granted_scopes = granted_scopes
            cred.status = 'Active'
            cred.last_error = ''
            cred.connected_by = state_obj.created_by
            cred.save()

        logger.info('Stored encrypted GBP OAuth credentials for Brand #%s', state_obj.brand_id)
        return cred

    @classmethod
    def refresh_brand_credential(cls, cred: BrandGBPCredential) -> str:
        """Refresh an expired brand access token using its encrypted refresh token."""
        if not settings.GBP_CLIENT_ID or not settings.GBP_CLIENT_SECRET:
            raise GoogleOAuthError('GBP_CLIENT_ID and GBP_CLIENT_SECRET are required to refresh tokens.')
        refresh_token = TokenCipher.decrypt(cred.encrypted_refresh_token)
        if not refresh_token:
            cred.status = 'Expired'
            cred.last_error = 'No refresh token stored; re-authorization required.'
            cred.save(update_fields=['status', 'last_error', 'updated_at'])
            raise GoogleOAuthError(cred.last_error)

        resp = requests.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                'client_id': settings.GBP_CLIENT_ID,
                'client_secret': settings.GBP_CLIENT_SECRET,
                'refresh_token': refresh_token,
                'grant_type': 'refresh_token',
            },
            timeout=15,
        )
        if resp.status_code >= 400:
            err_code = ''
            try:
                err_code = resp.json().get('error', '')
            except Exception:
                pass
            if err_code in ('invalid_grant', 'unauthorized_client'):
                cred.status = 'Revoked'
            else:
                cred.status = 'Expired'
            cred.last_error = f'Token refresh failed ({err_code or resp.status_code}).'
            cred.save(update_fields=['status', 'last_error', 'updated_at'])
            raise GoogleOAuthError(cred.last_error)

        payload = resp.json()
        new_access = payload.get('access_token', '')
        expires_in = int(payload.get('expires_in', 3600) or 3600)
        if not new_access:
            raise GoogleOAuthError('Google token refresh returned no access_token.')

        cred.encrypted_access_token = TokenCipher.encrypt(new_access)
        cred.token_expires_at = timezone.now() + timedelta(seconds=expires_in)
        cred.status = 'Active'
        cred.last_error = ''
        cred.save(update_fields=['encrypted_access_token', 'token_expires_at', 'status', 'last_error', 'updated_at'])
        return new_access
