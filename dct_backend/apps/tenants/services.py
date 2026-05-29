"""Tenant helpers — shared org + org-admin creation."""

from __future__ import annotations

from django.db import transaction

from apps.accounts.models import User
from apps.tenants.models import Organization


def get_org_admin(organization: Organization) -> User | None:
    """Return the primary active org admin for an organization, if any."""
    return (
        organization.users.filter(user_type="org_admin", is_active=True)
        .order_by("created_at")
        .first()
    )


def create_org_admin_user(
    organization: Organization,
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    is_active: bool = True,
    is_email_verified: bool = True,
) -> User:
    """Create an org_admin user that can sign in with email + password + org slug."""
    email = email.strip().lower()
    return User.objects.create_user(
        email=email,
        username=email,
        password=password,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        user_type="org_admin",
        organization=organization,
        is_active=is_active,
        is_email_verified=is_email_verified,
    )


def create_organization_with_admin(
    org_data: dict,
    admin_data: dict,
    *,
    is_active: bool = True,
    is_email_verified: bool = True,
) -> Organization:
    """Atomically create an organization and its first org admin user."""
    with transaction.atomic():
        org = Organization.objects.create(**org_data)
        create_org_admin_user(
            org,
            is_active=is_active,
            is_email_verified=is_email_verified,
            **admin_data,
        )
    return org
