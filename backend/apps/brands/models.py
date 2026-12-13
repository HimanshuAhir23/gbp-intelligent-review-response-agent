"""Brand configuration models."""

from django.conf import settings
from django.db import models


class Brand(models.Model):
    """Represents a parent brand with communication tone and guidelines."""

    TONE_CHOICES = [
        ('Professional', 'Professional'),
        ('Friendly', 'Friendly'),
        ('Premium', 'Premium'),
        ('Warm', 'Warm'),
        ('Formal', 'Formal'),
        ('Casual', 'Casual'),
        ('Empathetic', 'Empathetic'),
    ]

    brand_name = models.CharField(max_length=255, unique=True, db_index=True)
    communication_tone = models.CharField(
        max_length=50,
        choices=TONE_CHOICES,
        default='Professional',
    )
    brand_guidelines = models.TextField(blank=True, default='')
    preferred_language = models.CharField(max_length=20, default='en')
    vocabulary_preferences = models.JSONField(default=list, blank=True)
    prohibited_phrases = models.JSONField(default=list, blank=True)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='brands',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['brand_name']
        indexes = [
            models.Index(fields=['brand_name']),
        ]

    def __str__(self) -> str:
        return self.brand_name
