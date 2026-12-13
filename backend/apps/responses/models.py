"""AI-generated responses, semantic uniqueness history, guardrails, and bulk job models."""

from django.conf import settings
from django.db import models
from apps.brands.models import Brand
from apps.businesses.models import Business
from apps.reviews.models import Review


class UniquenessConfig(models.Model):
    """Global configurable parameters for the Semantic Uniqueness Engine."""

    SCOPE_CHOICES = [
        ('store', 'Store Level'),
        ('brand', 'Brand Level (All Stores Under Brand)'),
    ]

    similarity_threshold = models.FloatField(default=settings.DEFAULT_SIMILARITY_THRESHOLD)
    max_regeneration_attempts = models.PositiveSmallIntegerField(
        default=settings.DEFAULT_MAX_REGENERATION_ATTEMPTS
    )
    comparison_scope = models.CharField(
        max_length=20,
        choices=SCOPE_CHOICES,
        default=settings.DEFAULT_COMPARISON_SCOPE,
    )
    embedding_model = models.CharField(max_length=150, default=settings.EMBEDDING_MODEL)
    include_rejected_in_history = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Uniqueness Configuration'
        verbose_name_plural = 'Uniqueness Configuration'

    @classmethod
    def get_active(cls) -> 'UniquenessConfig':
        """Return or create the active singleton configuration."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self) -> str:
        return (
            f'Threshold={self.similarity_threshold}, '
            f'MaxAttempts={self.max_regeneration_attempts}, '
            f'Scope={self.comparison_scope}'
        )


class GeneratedResponse(models.Model):
    """Stores an AI-generated reply and its uniqueness, guardrail, approval, and publishing state."""

    GUARDRAIL_STATUS_CHOICES = [
        ('Passed', 'Passed'),
        ('Flagged', 'Flagged'),
        ('Blocked', 'Blocked'),
    ]

    APPROVAL_STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    PUBLISHING_STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Published', 'Published'),
        ('Failed', 'Failed'),
        ('Not Configured', 'Not Configured'),
    ]

    MANUAL_PUBLISHING_CHOICES = [
        ('Not Ready', 'Not Ready'),
        ('Ready for Manual Publishing', 'Ready for Manual Publishing'),
        ('Manually Published', 'Manually Published'),
    ]

    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name='generated_responses',
    )
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name='generated_responses',
    )
    brand = models.ForeignKey(
        Brand,
        on_delete=models.CASCADE,
        related_name='generated_responses',
    )
    generated_response = models.TextField()
    response_language = models.CharField(max_length=20, default='en')
    sentiment = models.CharField(max_length=20, default='Neutral', db_index=True)
    maximum_similarity = models.FloatField(default=0.0)
    uniqueness_score = models.FloatField(default=100.0)
    most_similar_response = models.TextField(blank=True, default='')
    similarity_level = models.CharField(max_length=32, default='Unique')
    uniqueness_flagged = models.BooleanField(default=False)
    guardrail_status = models.CharField(
        max_length=20,
        choices=GUARDRAIL_STATUS_CHOICES,
        default='Passed',
        db_index=True,
    )
    approval_status = models.CharField(
        max_length=20,
        choices=APPROVAL_STATUS_CHOICES,
        default='Pending',
        db_index=True,
    )
    publishing_status = models.CharField(
        max_length=24,
        choices=PUBLISHING_STATUS_CHOICES,
        default='Pending',
        db_index=True,
    )
    manual_publishing_status = models.CharField(
        max_length=32,
        choices=MANUAL_PUBLISHING_CHOICES,
        default='Not Ready',
        db_index=True,
    )
    manually_published_at = models.DateTimeField(null=True, blank=True)
    manually_published_by = models.CharField(max_length=150, blank=True, default='')
    requires_manual_review = models.BooleanField(default=False, db_index=True)
    manual_review_reason = models.TextField(blank=True, default='')
    generation_attempts = models.PositiveSmallIntegerField(default=1)
    error_details = models.TextField(blank=True, default='')
    generated_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['brand', 'business', 'approval_status']),
            models.Index(fields=['guardrail_status', 'requires_manual_review']),
            models.Index(fields=['publishing_status']),
        ]

    def __str__(self) -> str:
        return f'Response #{self.pk} for {self.review.external_review_id} ({self.approval_status})'


class ResponseHistory(models.Model):
    """Persistent historical response and embedding store for semantic uniqueness checks."""

    RESPONSE_STATUS_CHOICES = [
        ('Generated', 'Generated'),
        ('Edited', 'Edited'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Published', 'Published'),
        ('Manually Published', 'Manually Published'),
    ]

    brand = models.ForeignKey(
        Brand,
        on_delete=models.CASCADE,
        related_name='response_history',
    )
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name='response_history',
    )
    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name='response_history',
    )
    generated_response_record = models.ForeignKey(
        GeneratedResponse,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='history_entries',
    )
    generated_response = models.TextField()
    embedding_data = models.JSONField(default=list)
    response_status = models.CharField(
        max_length=32,
        choices=RESPONSE_STATUS_CHOICES,
        default='Generated',
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'response histories'
        indexes = [
            models.Index(fields=['brand', 'response_status']),
            models.Index(fields=['business', 'response_status']),
        ]

    def __str__(self) -> str:
        return f'History #{self.pk} ({self.business.business_name} - {self.response_status})'


class GuardrailFlag(models.Model):
    """Structured safety and compliance flag attached to a GeneratedResponse."""

    SEVERITY_CHOICES = [
        ('Low', 'Low'),
        ('Medium', 'Medium'),
        ('High', 'High'),
        ('Critical', 'Critical'),
    ]

    generated_response = models.ForeignKey(
        GeneratedResponse,
        on_delete=models.CASCADE,
        related_name='guardrail_flags',
    )
    flag_category = models.CharField(max_length=64, db_index=True)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='Medium')
    explanation = models.TextField()
    requires_manual_approval = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.flag_category} ({self.severity}) on Response #{self.generated_response_id}'


class BulkGenerationJob(models.Model):
    """Tracks asynchronous Celery bulk response generation jobs."""

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Processing', 'Processing'),
        ('Completed', 'Completed'),
        ('Partial', 'Partial'),
        ('Failed', 'Failed'),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    total_reviews = models.PositiveIntegerField(default=0)
    processed_count = models.PositiveIntegerField(default=0)
    success_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    error_details = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'BulkJob #{self.pk} ({self.status}: {self.processed_count}/{self.total_reviews})'
