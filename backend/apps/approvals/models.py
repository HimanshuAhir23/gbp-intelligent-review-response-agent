"""Human approval audit log models."""

from django.db import models
from apps.responses.models import GeneratedResponse


class ApprovalLog(models.Model):
    """Audit trail of all human review actions on generated responses."""

    ACTION_CHOICES = [
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Edited', 'Edited'),
        ('Regenerated', 'Regenerated'),
        ('Manually Published', 'Manually Published'),
    ]

    generated_response = models.ForeignKey(
        GeneratedResponse,
        on_delete=models.CASCADE,
        related_name='approval_logs',
    )
    action = models.CharField(max_length=32, choices=ACTION_CHOICES, db_index=True)
    action_by = models.CharField(max_length=150, default='reviewer')
    comments = models.TextField(blank=True, default='')
    previous_response_text = models.TextField(blank=True, default='')
    action_date = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-action_date']
        indexes = [
            models.Index(fields=['generated_response', 'action']),
        ]

    def __str__(self) -> str:
        return f'{self.action} by {self.action_by} on Response #{self.generated_response_id}'
