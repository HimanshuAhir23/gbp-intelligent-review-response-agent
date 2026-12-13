from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.brands.views import BrandViewSet

router = DefaultRouter()
router.register('', BrandViewSet, basename='brand')

urlpatterns = [
    path('', include(router.urls)),
]
