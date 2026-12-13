from django.urls import path
from apps.publishing.views import (
    GBPOAuthAuthorizeView,
    GBPOAuthCallbackView,
    GBPOAuthDisconnectView,
    GBPOAuthStatusView,
)

urlpatterns = [
    path('oauth/authorize/', GBPOAuthAuthorizeView.as_view(), name='gbp-oauth-authorize'),
    path('oauth/callback/', GBPOAuthCallbackView.as_view(), name='gbp-oauth-callback'),
    path('oauth/status/', GBPOAuthStatusView.as_view(), name='gbp-oauth-status'),
    path('oauth/disconnect/', GBPOAuthDisconnectView.as_view(), name='gbp-oauth-disconnect'),
]
