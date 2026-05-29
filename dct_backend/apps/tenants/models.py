"""
Tenant models for DCT Data Collection Platform.

Defines the Organization model which represents a tenant in the multi-tenant
SaaS platform. Each organization has a unique slug used as its URL identifier,
a status lifecycle (active / suspended / deleted), optional logo, and a
configurable data-retention policy.

TimestampMixin is imported from common.mixins.

Requirements: 1.1, 1.5, 11.1
"""

import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from common.mixins import TimestampMixin
from common.validators import validate_image_extension, validate_slug


# ---------------------------------------------------------------------------
# Organization
# ---------------------------------------------------------------------------


class Organization(TimestampMixin):
    """
    Represents a tenant organization on the DCT platform.

    Each organization owns its own set of forms, agents, submissions, and
    analytics data. The slug is the human-readable URL identifier used in
    agent login and API routing.

    Billing FK to billing.Plan will be added once the billing app models
    are implemented to avoid circular imports.
    # TODO: Add billing_plan FK → billing.Plan (SET_NULL) once billing models exist.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        DELETED = "deleted", "Deleted"

    # ── Primary key ──────────────────────────────────────────────────────────
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    # ── Identity ─────────────────────────────────────────────────────────────
    name = models.CharField(max_length=255)
    slug = models.SlugField(
        max_length=100,
        unique=True,
        help_text="URL-safe identifier used in agent login and API routing (3–100 chars).",
        validators=[validate_slug],
    )
    email = models.EmailField(
        unique=True,
        help_text="Primary contact / owner email for the organization.",
    )
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    website = models.URLField(blank=True)
    country = models.CharField(max_length=100, blank=True)

    # ── Logo ─────────────────────────────────────────────────────────────────
    logo = models.ImageField(
        upload_to="org_logos/",
        null=True,
        blank=True,
        validators=[validate_image_extension],
        help_text="Organization logo. Accepted formats: JPEG, PNG, SVG. Max 2 MB.",
    )

    # ── Status ───────────────────────────────────────────────────────────────
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    # ── Data retention ───────────────────────────────────────────────────────
    data_retention_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1, message="Data retention must be at least 1 day."),
            MaxValueValidator(3650, message="Data retention must not exceed 3650 days (10 years)."),
        ],
        help_text="Number of days to retain submissions before archival (1–3650). "
                  "Leave blank to retain indefinitely.",
    )

    # ── Billing placeholder ──────────────────────────────────────────────────
    # TODO: billing_plan = models.ForeignKey(
    #     "billing.Plan",
    #     null=True,
    #     blank=True,
    #     on_delete=models.SET_NULL,
    #     related_name="organizations",
    # )

    # ────────────────────────────────────────────────────────────────────────

    class Meta:
        db_table = "tenants_organizations"
        verbose_name = "Organization"
        verbose_name_plural = "Organizations"
        indexes = [
            models.Index(fields=["slug"], name="tenants_org_slug_idx"),
            models.Index(fields=["status"], name="tenants_org_status_idx"),
        ]
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
