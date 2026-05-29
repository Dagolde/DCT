from rest_framework.permissions import BasePermission


class IsSuperAdmin(BasePermission):
    """Only super_admin user type."""
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and request.user.user_type == "super_admin"
        )


class IsSubSuperAdmin(BasePermission):
    """super_admin or sub_super_admin."""
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and request.user.user_type in ("super_admin", "sub_super_admin")
        )


class IsOrgAdmin(BasePermission):
    """Only org_admin of an active organization."""
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and request.user.user_type == "org_admin"
            and request.user.organization
            and request.user.organization.status == "active"
        )


class IsOrgAdminOrUser(BasePermission):
    """org_admin or org_user in an active org."""
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and request.user.user_type in ("org_admin", "org_user")
            and request.user.organization
            and request.user.organization.status == "active"
        )


class IsOrgMember(BasePermission):
    """Any user belonging to an active organization."""
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and request.user.organization is not None
            and request.user.organization.status == "active"
        )


class IsAgent(BasePermission):
    """Only agents of an active organization."""
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and request.user.user_type == "agent"
            and request.user.organization
            and request.user.organization.status == "active"
        )


def HasSuperAdminPermission(section: str):
    """
    super_admin: full access.
    sub_super_admin: requires super_admin_role.permissions[section].
    """
    class _Permission(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            if not user or not user.is_authenticated:
                return False
            if user.user_type == "super_admin":
                return True
            if user.user_type == "sub_super_admin":
                try:
                    return bool(user.super_admin_role.permissions.get(section, False))
                except Exception:
                    return False
            return False

    _Permission.__name__ = f"HasSuperAdminPermission_{section}"
    return _Permission


def HasRolePermission(section: str):
    """
    Factory returning a permission class for a dashboard section.
    Requires the feature on the organization's billing plan, then:
    - org_admin: allowed if the plan includes the feature
    - org_user: also requires role.permissions[section] == True
    """
    class _Permission(BasePermission):
        def has_permission(self, request, view):
            from apps.billing.services import org_has_feature

            user = request.user
            if not user or not user.is_authenticated:
                return False
            org = getattr(user, "organization", None)
            if not org or org.status != "active":
                return False
            if not org_has_feature(org, section, user=user):
                return False
            if user.user_type == "org_admin":
                return True
            if user.user_type == "org_user":
                try:
                    return bool(user.role_assignment.role.permissions.get(section, False))
                except Exception:
                    return False
            return False

    _Permission.__name__ = f"HasRolePermission_{section}"
    return _Permission
