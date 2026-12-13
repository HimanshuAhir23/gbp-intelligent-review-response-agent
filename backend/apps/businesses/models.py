"""Business / store location models."""

from django.db import models
from apps.brands.models import Brand


class Business(models.Model):
    """Represents a specific store or business location under a Brand."""

    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        related_name='businesses',
    )
    business_name = models.CharField(max_length=255, db_index=True)
    business_category = models.CharField(max_length=150, blank=True, default='')
    location = models.CharField(max_length=255, blank=True, default='')
    gbp_location_id = models.CharField(max_length=150, unique=True, db_index=True)
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'businesses'
        ordering = ['business_name']
        indexes = [
            models.Index(fields=['brand', 'business_name']),
            models.Index(fields=['gbp_location_id']),
        ]

    def __str__(self) -> str:
        return f'{self.business_name} ({self.brand.brand_name})'
