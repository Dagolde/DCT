"""Plan access helpers — enforce subscription features and limits per organization."""

from __future__ import annotations

from apps.billing.feature_catalog import PLAN_FEATURE_KEY_SET, normalize_feature_flags
from apps.billing.models import BillingPlan, OrganizationSubscription


def get_org_subscription(organization):
    """Active or trialing subscription for an organization, if any."""
    if not organization:
        return None
    try:
        sub = organization.subscription
    except OrganizationSubscription.DoesNotExist:
        return None
    if sub.status in ("active", "trialing"):
        return sub
    return None


def get_org_plan(organization) -> BillingPlan | None:
    sub = get_org_subscription(organization)
    return sub.plan if sub else None


def org_plan_features(organization) -> dict:
    plan = get_org_plan(organization)
    if not plan:
        return {k: False for k in PLAN_FEATURE_KEY_SET}
    return normalize_feature_flags(plan.features, PLAN_FEATURE_KEY_SET)


def org_has_feature(organization, feature_key: str, user=None) -> bool:
    """
    Return whether the organization's plan includes a feature.
    Org admins may always access billing to purchase or manage a plan.
    """
    if feature_key == "billing" and user and getattr(user, "user_type", None) == "org_admin":
        return True
    return bool(org_plan_features(organization).get(feature_key, False))


def check_plan_limit(organization, limit_name: str) -> tuple[bool, int, int]:
    """
    Check numeric plan limits. Returns (allowed, current_count, max_allowed).
    limit_name: max_agents | max_forms | max_submissions
    """
    plan = get_org_plan(organization)
    if not plan:
        return False, 0, 0

    if limit_name == "max_agents":
        current = organization.users.filter(user_type="agent", is_active=True).count()
        max_allowed = plan.max_agents
    elif limit_name == "max_forms":
        current = organization.forms.count()
        max_allowed = plan.max_forms
    elif limit_name == "max_submissions":
        current = organization.submissions.count()
        max_allowed = plan.max_submissions
    else:
        return True, 0, 999999

    return current < max_allowed, current, max_allowed


def effective_permissions_for_user(user) -> dict:
    """Merged plan + role permissions for org dashboard gating."""
    org = getattr(user, "organization", None)
    plan_features = org_plan_features(org) if org else {}

    if not user or not user.is_authenticated:
        return {}

    if user.user_type == "org_admin":
        perms = dict(plan_features)
        perms["billing"] = True
        perms["users"] = True
        perms["roles"] = True
        return perms

    if user.user_type == "org_user":
        try:
            role_perms = user.role_assignment.role.permissions or {}
        except Exception:
            role_perms = {}
        return {
            k: bool(plan_features.get(k)) and bool(role_perms.get(k))
            for k in PLAN_FEATURE_KEY_SET
        }

    return {}
