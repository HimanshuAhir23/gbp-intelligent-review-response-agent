"""Object-level brand/business access control helpers."""

from __future__ import annotations

from django.conf import settings
from django.db.models import QuerySet


def user_can_access_brand(user, brand) -> bool:
    """Return True if the user is staff/superuser or a member of the brand."""
    if not settings.REQUIRE_AUTH:
        return True
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    return brand.members.filter(pk=user.pk).exists()


def scope_queryset_for_user(queryset: QuerySet, user, brand_lookup: str = 'brand') -> QuerySet:
    """Restrict a queryset to brands accessible by the authenticated user."""
    if not settings.REQUIRE_AUTH:
        return queryset
    if not user or not user.is_authenticated:
        return queryset.none()
    if user.is_superuser or user.is_staff:
        return queryset
    if not brand_lookup:
        return queryset.filter(members=user).distinct()
    return queryset.filter(**{f'{brand_lookup}__members': user}).distinct()
