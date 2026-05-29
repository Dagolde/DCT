"""
Custom exception handler for DCT Data Collection Platform.

Wraps DRF's default exception handler to produce a consistent error envelope:

    {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "One or more fields failed validation.",
            "fields": {
                "slug": ["This slug is already taken."],
                "email": ["Enter a valid email address."]
            }
        }
    }
"""

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """
    Intercept DRF exceptions and reformat them into the DCT error envelope.
    Falls back to DRF's default handler for unrecognised exceptions.
    """
    response = exception_handler(exc, context)

    if response is None:
        return None

    error_code = _map_status_to_code(response.status_code, exc)
    message = _extract_message(response.data, response.status_code)
    fields = _extract_fields(response.data)

    error_body = {
        "error": {
            "code": error_code,
            "message": message,
        }
    }
    if fields:
        error_body["error"]["fields"] = fields

    response.data = error_body
    return response


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_STATUS_CODE_MAP = {
    400: "VALIDATION_ERROR",
    401: "AUTHENTICATION_FAILED",
    403: "PERMISSION_DENIED",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    429: "RATE_LIMIT_EXCEEDED",
    500: "INTERNAL_ERROR",
    501: "NOT_IMPLEMENTED",
    503: "SERVICE_UNAVAILABLE",
    504: "AI_SERVICE_TIMEOUT",
}


def _map_status_to_code(status_code: int, exc) -> str:
    # Check for specific exception types first.
    from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated

    if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
        # Distinguish between invalid token and missing token.
        detail = str(getattr(exc, "detail", ""))
        if "token" in detail.lower() or "invalid" in detail.lower():
            return "TOKEN_INVALID"
        return "AUTHENTICATION_FAILED"

    return _STATUS_CODE_MAP.get(status_code, "INTERNAL_ERROR")


def _extract_message(data, status_code: int) -> str:
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        if status_code == 400:
            return "One or more fields failed validation."
    if isinstance(data, list) and data:
        return str(data[0])
    return "An error occurred."


def _extract_fields(data) -> dict:
    """
    Extract field-level errors from DRF validation error data.
    Returns a dict mapping field names to lists of error strings, or None.
    """
    if not isinstance(data, dict):
        return None

    fields = {}
    for key, value in data.items():
        if key == "detail":
            continue
        if isinstance(value, list):
            fields[key] = [str(v) for v in value]
        elif isinstance(value, str):
            fields[key] = [value]
        elif isinstance(value, dict):
            # Nested serializer errors — flatten one level.
            fields[key] = [str(v) for sublist in value.values() for v in (sublist if isinstance(sublist, list) else [sublist])]

    return fields if fields else None
