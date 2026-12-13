from django.urls import path
from apps.exports.views import ExportResponsesExcelView

urlpatterns = [
    path('responses/', ExportResponsesExcelView.as_view(), name='export-responses'),
]
