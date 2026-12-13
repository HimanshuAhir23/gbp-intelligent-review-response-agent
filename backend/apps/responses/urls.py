from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.responses.views import GeneratedResponseViewSet

router = DefaultRouter()
router.register('', GeneratedResponseViewSet, basename='generated-response')

urlpatterns = [
    path('', include(router.urls)),
]
