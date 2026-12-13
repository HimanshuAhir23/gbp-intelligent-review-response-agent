"""Custom DRF exception handling for consistent structured error responses."""

import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """Return structured JSON errors and log unexpected exceptions."""
    response = exception_handler(exc, context)
    if response is not None:
        return Response(
            {
                'error': True,
                'status_code': response.status_code,
                'detail': response.data,
            },
            status=response.status_code,
        )

    logger.exception("Unhandled exception in %s", context.get('view'))
    return Response(
        {
            'error': True,
            'status_code': status.HTTP_500_INTERNAL_SERVER_ERROR,
            'detail': 'An unexpected internal error occurred.',
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
