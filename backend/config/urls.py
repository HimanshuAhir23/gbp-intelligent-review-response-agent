"""URL configuration for GBP Intelligent Review Response Agent."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path('admin/', admin.site.urls),
    # OpenAPI / Swagger
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    # Auth
    path('api/auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    # API Modules
    path('api/brands/', include('apps.brands.urls')),
    path('api/businesses/', include('apps.businesses.urls')),
    path('api/reviews/', include('apps.reviews.urls')),
    path('api/responses/', include('apps.responses.urls')),
    path('api/uniqueness/', include('apps.responses.uniqueness_urls')),
    path('api/approvals/', include('apps.approvals.urls')),
    path('api/publishing/', include('apps.publishing.urls')),
    path('api/exports/', include('apps.exports.urls')),
    path('api/dashboard/', include('apps.responses.dashboard_urls')),
]
