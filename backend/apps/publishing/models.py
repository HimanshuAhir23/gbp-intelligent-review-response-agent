"""Google Business Profile publishing attempt log models."""

from django.db import models
from apps.responses.models import GeneratedResponse


class PublishingAttempt(models.Model):
    """Records every GBP publishing attempt and its truthful outcome."""

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Published', 'Published'),
        ('Failed', 'Failed'),
        ('Not Configured', 'Not Configured'),
    ]

    generated_response = models.ForeignKey(
        GeneratedResponse,
        on_delete=models.CASCADE,
        related_name='publishing_attempts',
    )
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default='Pending')
    provider = models.CharField(max_length=64, default='google_business_profile')
    external_reply_id = models.CharField(max_length=255, blank=True, default='')
    error_message = models.TextField(blank=True, default='')
    attempted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-attempted_at']

    def __str__(self) -> str:
        return f'PublishAttempt #{self.pk} ({self.status})'
