"""Input sanitization helpers for review and user-supplied text."""

import re
from django.utils.html import strip_tags

CONTROL_CHARS_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def sanitize_text(value: str | None, max_length: int | None = None) -> str:
    """Strip HTML tags, control characters, and excess surrounding whitespace."""
    if not value:
        return ''
    cleaned = strip_tags(str(value))
    cleaned = CONTROL_CHARS_RE.sub('', cleaned)
    cleaned = cleaned.strip()
    if max_length is not None and len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip()
    return cleaned
