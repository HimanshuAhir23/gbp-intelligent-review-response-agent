from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.businesses.views import BusinessViewSet

router = DefaultRouter()
router.register('', BusinessViewSet, basename='business')

urlpatterns = [
    path('', include(router.urls)),
]
