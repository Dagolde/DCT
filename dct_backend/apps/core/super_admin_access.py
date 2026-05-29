"""Effective super-admin dashboard permissions for profile / nav gating."""

from apps.core.super_admin_catalog import (
    SUPER_ADMIN_PERMISSION_KEY_SET,
    normalize_super_admin_permissions,
)


def effective_super_admin_permissions(user) -> dict:
    if not user or not user.is_authenticated:
        return {}
    if user.user_type == "super_admin":
        return {k: True for k in SUPER_ADMIN_PERMISSION_KEY_SET}
    if user.user_type == "sub_super_admin":
        try:
            return normalize_super_admin_permissions(user.super_admin_role.permissions)
        except Exception:
            return {k: False for k in SUPER_ADMIN_PERMISSION_KEY_SET}
    return {}
