"""
Input validation utilities for DCT Data Collection Platform.

Provides:
  - sanitize_text(value)         — strip dangerous patterns, raise on injection attempts
  - validate_slug(value)         — enforce 3–63 lowercase alphanumeric/hyphen slug
  - validate_file_size(file, mb) — enforce maximum file size
  - validate_image_extension(f)  — allow only JPEG, PNG, SVG
  - validate_attachment_extension(f) — allow image, PDF, document types
"""

import logging
import re

from django.core.exceptions import ValidationError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Injection pattern detection
# ---------------------------------------------------------------------------

# Patterns that indicate SQL injection attempts.
_SQL_INJECTION_PATTERNS = re.compile(
    r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|UNION|TRUNCATE|GRANT|REVOKE)\b"
    r"|--|;|\bOR\b\s+\d+\s*=\s*\d+|\bAND\b\s+\d+\s*=\s*\d+)",
    re.IGNORECASE,
)

# Patterns that indicate XSS attempts.
_XSS_PATTERNS = re.compile(
    r"(<script[\s\S]*?>[\s\S]*?</script>|javascript\s*:|on\w+\s*=|<iframe|<object|<embed)",
    re.IGNORECASE,
)

# Patterns that indicate command injection attempts.
_CMD_INJECTION_PATTERNS = re.compile(
    r"(;|\||&&|\$\(|`|\beval\b|\bexec\b|\bsystem\b|\bpassthru\b|\bshell_exec\b)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Slug validation
# ---------------------------------------------------------------------------

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
_SLUG_MIN_LENGTH = 3
_SLUG_MAX_LENGTH = 63


def validate_slug(value: str) -> str:
    """
    Validate an organization URL slug.

    Rules (from Requirement 1.5):
      - 3 to 63 characters
      - Lowercase alphanumeric characters and hyphens only
      - Must not start or end with a hyphen

    Returns the validated slug unchanged.
    Raises ValidationError on failure.
    """
    if not value:
        raise ValidationError("Slug must not be empty.")

    if len(value) < _SLUG_MIN_LENGTH or len(value) > _SLUG_MAX_LENGTH:
        raise ValidationError(
            f"Slug must be between {_SLUG_MIN_LENGTH} and {_SLUG_MAX_LENGTH} characters."
        )

    if not re.match(r"^[a-z0-9][a-z0-9-]*[a-z0-9]$", value) and len(value) >= 2:
        raise ValidationError(
            "Slug may only contain lowercase letters, digits, and hyphens, "
            "and must not start or end with a hyphen."
        )

    if re.search(r"[^a-z0-9-]", value):
        raise ValidationError(
            "Slug may only contain lowercase letters, digits, and hyphens."
        )

    return value


# ---------------------------------------------------------------------------
# Input sanitization
# ---------------------------------------------------------------------------


def sanitize_text(value: str, field_name: str = "input", request=None) -> str:
    """
    Scan a text value for injection patterns.

    Raises ValidationError (HTTP 400) if a dangerous pattern is detected.
    Logs the attempt with the field name and, if available, the user ID and IP.

    Args:
        value:      The string to validate.
        field_name: Name of the field (used in error messages and logs).
        request:    Optional Django request object for logging context.

    Returns:
        The original value unchanged if no patterns are detected.
    """
    if not isinstance(value, str):
        return value

    user_id = getattr(getattr(request, "user", None), "id", "anonymous")
    ip = _get_client_ip(request) if request else "unknown"

    if _SQL_INJECTION_PATTERNS.search(value):
        logger.warning(
            "SQL injection attempt detected in field '%s' — user_id=%s ip=%s",
            field_name,
            user_id,
            ip,
        )
        raise ValidationError(f"Invalid characters detected in {field_name}.")

    if _XSS_PATTERNS.search(value):
        logger.warning(
            "XSS attempt detected in field '%s' — user_id=%s ip=%s",
            field_name,
            user_id,
            ip,
        )
        raise ValidationError(f"Invalid characters detected in {field_name}.")

    if _CMD_INJECTION_PATTERNS.search(value):
        logger.warning(
            "Command injection attempt detected in field '%s' — user_id=%s ip=%s",
            field_name,
            user_id,
            ip,
        )
        raise ValidationError(f"Invalid characters detected in {field_name}.")

    return value


def _get_client_ip(request) -> str:
    """Extract the real client IP from the request, respecting X-Forwarded-For."""
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


# ---------------------------------------------------------------------------
# File validators
# ---------------------------------------------------------------------------

_ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".svg"}
_ALLOWED_ATTACHMENT_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp",  # images
    ".pdf",                                      # PDF
    ".doc", ".docx",                             # Word
    ".xls", ".xlsx",                             # Excel
    ".txt",                                      # plain text
}


def validate_file_size(file, max_mb: float = 2.0):
    """
    Raise ValidationError if the uploaded file exceeds max_mb megabytes.

    Args:
        file:   An InMemoryUploadedFile or TemporaryUploadedFile.
        max_mb: Maximum allowed size in megabytes.
    """
    max_bytes = int(max_mb * 1024 * 1024)
    if file.size > max_bytes:
        raise ValidationError(
            f"File size must not exceed {max_mb} MB. "
            f"Uploaded file is {file.size / (1024 * 1024):.1f} MB."
        )


def validate_image_extension(file):
    """
    Raise ValidationError if the file extension is not JPEG, PNG, or SVG.
    Used for organization logo uploads (Requirement 11.1).
    """
    import os

    ext = os.path.splitext(file.name)[1].lower()
    if ext not in _ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f"Unsupported image format '{ext}'. "
            f"Allowed formats: {', '.join(sorted(_ALLOWED_IMAGE_EXTENSIONS))}."
        )


def validate_attachment_extension(file):
    """
    Raise ValidationError if the file extension is not an allowed attachment type.
    Used for issue report attachments (Requirement 15.2).
    """
    import os

    ext = os.path.splitext(file.name)[1].lower()
    if ext not in _ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file type '{ext}'. "
            f"Allowed types: image, PDF, Word, Excel, or plain text."
        )


# ---------------------------------------------------------------------------
# Rejection reason validator
# ---------------------------------------------------------------------------


def validate_rejection_reason(value: str) -> str:
    """
    Validate a submission rejection reason (Requirement 4.3).

    Rules:
      - 1 to 500 non-blank characters.

    Returns the stripped value.
    Raises ValidationError on failure.
    """
    if not value or not value.strip():
        raise ValidationError("Rejection reason must not be blank.")

    stripped = value.strip()
    if len(stripped) > 500:
        raise ValidationError("Rejection reason must not exceed 500 characters.")

    return stripped
