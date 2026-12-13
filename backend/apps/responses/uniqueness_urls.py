from django.urls import path
from apps.responses.views import UniquenessConfigView

urlpatterns = [
    path('config/', UniquenessConfigView.as_view(), name='uniqueness-config'),
]
