"""
Permissions assignable to SuperAdminRole (sub-super-admin access).

Keys align with super-admin dashboard sections and API areas.
"""

SUPER_ADMIN_PERMISSION_KEYS = [
    ("organizations", "Organizations"),
    ("platform_users", "All users"),
    ("sub_admins", "Sub-admins"),
    ("billing", "Billing & plans"),
    ("invoices", "Invoices"),
    ("audit", "Audit logs"),
    ("settings", "System settings"),
    ("analytics", "Analytics"),
    ("sa_roles", "Super admin roles"),
]

SUPER_ADMIN_PERMISSION_KEY_SET = {k for k, _ in SUPER_ADMIN_PERMISSION_KEYS}


def normalize_super_admin_permissions(raw: dict | None) -> dict:
    if not raw:
        return {k: False for k in SUPER_ADMIN_PERMISSION_KEY_SET}
    return {k: bool(raw.get(k, False)) for k in SUPER_ADMIN_PERMISSION_KEY_SET}


def super_admin_permission_catalog_response():
    return {
        "permissions": [{"key": k, "label": label} for k, label in SUPER_ADMIN_PERMISSION_KEYS],
    }
