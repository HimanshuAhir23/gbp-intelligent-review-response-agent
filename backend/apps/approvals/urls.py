from django.urls import path
from apps.approvals.views import ApprovalLogListView, PendingApprovalsView

urlpatterns = [
    path('pending/', PendingApprovalsView.as_view(), name='approvals-pending'),
    path('logs/', ApprovalLogListView.as_view(), name='approvals-logs'),
]
