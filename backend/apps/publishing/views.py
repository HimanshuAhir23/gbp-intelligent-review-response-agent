"""Google Business Profile OAuth2 authorization, callback, and status endpoints."""

from __future__ import annotations

from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.brands.models import Brand
from apps.publishing.models import BrandGBPCredential
from common.permissions import user_can_access_brand
from services.publishing.crypto import TokenEncryptionError
from services.publishing.oauth import GoogleOAuthError, GoogleOAuthService


def _require_admin_for_brand(request, brand: Brand) -> None:
    if settings.REQUIRE_AUTH:
        if not (request.user and request.user.is_authenticated):
            raise PermissionDenied('Authentication required.')
        if not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied('Administrator privileges are required for OAuth configuration.')
        if not user_can_access_brand(request.user, brand):
            raise PermissionDenied('You do not have access to this brand.')


class GBPOAuthAuthorizeView(APIView):
    """POST /api/publishing/oauth/authorize/ -> Returns Google OAuth2 consent URL."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        brand_id = request.data.get('brand_id')
        redirect_uri = request.data.get('redirect_uri') or None
        if not brand_id:
            return Response({'error': 'brand_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            brand = Brand.objects.get(pk=brand_id)
        except Brand.DoesNotExist:
            return Response({'error': 'Brand not found.'}, status=status.HTTP_404_NOT_FOUND)

        _require_admin_for_brand(request, brand)
        actor = request.user.username if request.user and request.user.is_authenticated else 'admin'

        try:
            data = GoogleOAuthService.create_authorization_url(
                brand=brand,
                created_by=actor,
                redirect_uri=redirect_uri,
            )
        except GoogleOAuthError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(data, status=status.HTTP_200_OK)


class GBPOAuthCallbackView(APIView):
    """GET /api/publishing/oauth/callback/ -> Exchanges OAuth code for encrypted brand tokens."""

    permission_classes = [AllowAny]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        state = request.query_params.get('state', '')
        code = request.query_params.get('code', '')
        error = request.query_params.get('error', '')

        try:
            cred = GoogleOAuthService.handle_callback(state=state, code=code, error=error)
        except (GoogleOAuthError, TokenEncryptionError) as exc:
            return Response(
                {'connected': False, 'error': str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'connected': True,
                'brand_id': cred.brand_id,
                'brand_name': cred.brand.brand_name,
                'status': cred.status,
                'granted_scopes': cred.granted_scopes,
                'has_refresh_token': bool(cred.encrypted_refresh_token),
                'token_expires_at': cred.token_expires_at,
            },
            status=status.HTTP_200_OK,
        )


class GBPOAuthStatusView(APIView):
    """GET /api/publishing/oauth/status/?brand=<id> -> Non-secret OAuth status for a brand."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        brand_id = request.query_params.get('brand')
        if not brand_id:
            return Response({'error': 'brand query parameter is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            brand = Brand.objects.get(pk=brand_id)
        except Brand.DoesNotExist:
            return Response({'error': 'Brand not found.'}, status=status.HTTP_404_NOT_FOUND)

        if not user_can_access_brand(request.user, brand):
            raise PermissionDenied('You do not have access to this brand.')

        cred = BrandGBPCredential.objects.filter(brand=brand).first()
        env_fallback = bool(
            settings.GBP_OAUTH_ACCESS_TOKEN
            or (settings.GBP_CLIENT_ID and settings.GBP_CLIENT_SECRET and settings.GBP_REFRESH_TOKEN)
        )
        return Response({
            'brand_id': brand.id,
            'brand_name': brand.brand_name,
            'publishing_enabled': settings.GBP_PUBLISHING_ENABLED,
            'connected': bool(cred and cred.status == 'Active'),
            'status': cred.status if cred else 'Disconnected',
            'granted_scopes': cred.granted_scopes if cred else [],
            'token_expires_at': cred.token_expires_at if cred else None,
            'has_refresh_token': bool(cred and cred.encrypted_refresh_token),
            'last_error': cred.last_error if cred else '',
            'env_fallback_configured': env_fallback,
        })


class GBPOAuthDisconnectView(APIView):
    """POST /api/publishing/oauth/disconnect/ -> Clears stored encrypted OAuth tokens for a brand."""

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        brand_id = request.data.get('brand_id')
        if not brand_id:
            return Response({'error': 'brand_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            brand = Brand.objects.get(pk=brand_id)
        except Brand.DoesNotExist:
            return Response({'error': 'Brand not found.'}, status=status.HTTP_404_NOT_FOUND)

        _require_admin_for_brand(request, brand)

        cred = BrandGBPCredential.objects.filter(brand=brand).first()
        if cred:
            cred.encrypted_access_token = ''
            cred.encrypted_refresh_token = ''
            cred.token_expires_at = None
            cred.status = 'Disconnected'
            cred.last_error = ''
            cred.save()
        return Response({'disconnected': True, 'brand_id': brand.id})
