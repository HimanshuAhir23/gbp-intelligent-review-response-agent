"""Google Business Profile publishing attempt logs and encrypted brand OAuth credentials."""

from django.db import models
from apps.brands.models import Brand
from apps.responses.models import GeneratedResponse


class BrandGBPCredential(models.Model):
    """Stores encrypted per-brand Google Business Profile OAuth tokens."""

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Expired', 'Expired'),
        ('Revoked', 'Revoked'),
        ('Disconnected', 'Disconnected'),
    ]

    brand = models.OneToOneField(
        Brand,
        on_delete=models.CASCADE,
        related_name='gbp_credential',
    )
    encrypted_access_token = models.TextField(blank=True, default='')
    encrypted_refresh_token = models.TextField(blank=True, default='')
    token_expires_at = models.DateTimeField(null=True, blank=True)
    granted_scopes = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default='Active')
    last_error = models.TextField(blank=True, default='')
    connected_by = models.CharField(max_length=150, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self) -> str:
        return f'GBPCredential({self.brand.brand_name}: {self.status})'


class OAuthStateToken(models.Model):
    """Single-use, expiring OAuth2 state token for CSRF and code-replay protection."""

    state = models.CharField(max_length=128, unique=True, db_index=True)
    brand = models.ForeignKey(
        Brand,
        on_delete=models.CASCADE,
        related_name='oauth_states',
    )
    redirect_uri = models.URLField(max_length=500)
    created_by = models.CharField(max_length=150, blank=True, default='')
    expires_at = models.DateTimeField()
    consumed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'OAuthState({self.brand_id}, consumed={self.consumed})'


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
