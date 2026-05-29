"""
Canonical feature keys for billing plans and org role permissions.

Plans: super-admin selects which features an organization receives via subscription.
Roles: org admin selects which sections an org_user may access (must be enabled on plan).
"""

# Features that can be included on a BillingPlan (subscription entitlements)
PLAN_FEATURE_KEYS = [
    ("forms", "Forms"),
    ("submissions", "Submissions"),
    ("agents", "Agents"),
    ("analytics", "Analytics"),
    ("reports", "Reports"),
    ("exports", "Data export & import"),
    ("data_management", "Data management"),
    ("issues", "Issue reports"),
    ("settings", "Organization settings"),
]

# Permissions assignable on AdminRole (org_user access within plan limits)
ROLE_PERMISSION_KEYS = [
    ("forms", "Forms"),
    ("submissions", "Submissions"),
    ("agents", "Agents"),
    ("analytics", "Analytics"),
    ("reports", "Reports"),
    ("exports", "Data export & import"),
    ("data_management", "Data management"),
    ("issues", "Issue reports"),
]

PLAN_FEATURE_KEY_SET = {k for k, _ in PLAN_FEATURE_KEYS}
ROLE_PERMISSION_KEY_SET = {k for k, _ in ROLE_PERMISSION_KEYS}


def feature_catalog_response():
    return {
        "plan_features": [{"key": k, "label": l} for k, l in PLAN_FEATURE_KEYS],
        "role_permissions": [{"key": k, "label": l} for k, l in ROLE_PERMISSION_KEYS],
    }


def normalize_feature_flags(raw: dict | None, allowed_keys: set[str]) -> dict:
    """Build {key: bool} from input, only for known keys."""
    if not raw:
        return {k: False for k in allowed_keys}
    return {k: bool(raw.get(k, False)) for k in allowed_keys}
