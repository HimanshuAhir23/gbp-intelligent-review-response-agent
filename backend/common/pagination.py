"""Standard pagination classes for REST APIs."""

from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    """Paginates API responses with configurable page_size up to 100."""

    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
