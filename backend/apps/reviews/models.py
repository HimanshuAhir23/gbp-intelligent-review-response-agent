"""Customer review models."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from apps.businesses.models import Business
from apps.imports.models import ImportBatch


class Review(models.Model):
    """Stores an ingested customer review and its analyzed context."""

    SENTIMENT_CHOICES = [
        ('Pending', 'Pending'),
        ('Positive', 'Positive'),
        ('Negative', 'Negative'),
        ('Neutral', 'Neutral'),
        ('Mixed', 'Mixed'),
    ]

    PROCESSING_CHOICES = [
        ('Pending', 'Pending'),
        ('Processed', 'Processed'),
        ('Failed', 'Failed'),
    ]

    external_review_id = models.CharField(max_length=150, unique=True, db_index=True)
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    import_batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviews',
    )
    reviewer_name = models.CharField(max_length=255, blank=True, default='Anonymous')
    review_text = models.TextField()
    star_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    review_date = models.DateTimeField(db_index=True)
    detected_language = models.CharField(max_length=20, default='en', db_index=True)
    review_sentiment = models.CharField(
        max_length=20,
        choices=SENTIMENT_CHOICES,
        default='Pending',
        db_index=True,
    )
    customer_intent = models.CharField(max_length=150, blank=True, default='')
    analysis_details = models.JSONField(default=dict, blank=True)
    processing_status = models.CharField(
        max_length=20,
        choices=PROCESSING_CHOICES,
        default='Pending',
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-review_date', '-created_at']
        indexes = [
            models.Index(fields=['business', 'review_sentiment']),
            models.Index(fields=['processing_status', 'created_at']),
        ]

    def __str__(self) -> str:
        return f'{self.external_review_id} ({self.star_rating}★ - {self.review_sentiment})'
