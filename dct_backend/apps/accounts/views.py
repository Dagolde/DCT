"""
Accounts views — authentication and user management.
Tasks: 5.1, 5.4, 5.6, 5.7, 5.9, 5.11
"""
import math
import re

from django.contrib.auth import authenticate
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import AdminRole, AgentProfile, User, UserRole
from apps.tenants.models import Organization
from common.lockout import (
    clear_failed_attempts,
    is_locked_out,
    record_failed_attempt,
)
from common.permissions import HasRolePermission, IsOrgAdmin, IsOrgAdminOrUser


def _build_jwt(user, request):
    """Issue JWT tokens with custom claims."""
    refresh = RefreshToken.for_user(user)
    refresh["user_type"] = user.user_type
    refresh["org_slug"] = user.organization.slug if user.organization else None
    if user.organization:
        refresh["tenant_id"] = str(user.organization.id)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user_type": user.user_type,
        "org_slug": user.organization.slug if user.organization else None,
        "user": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "avatar": (
                request.build_absolute_uri(user.avatar.url) if user.avatar else None
            ),
        },
    }


# ── Registration ─────────────────────────────────────────────────────────────

class RegisterOrganizationView(generics.GenericAPIView):
    """POST /api/auth/register/ — creates org + owner admin atomically."""
    permission_classes = [AllowAny]

    SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{1,61}[a-z0-9]$")

    def post(self, request):
        data = request.data
        errors = {}

        name = (data.get("name") or "").strip()
        slug = (data.get("slug") or "").strip().lower()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        phone = (data.get("phone") or "").strip()

        if not name:
            errors["name"] = ["This field is required."]
        if not slug:
            errors["slug"] = ["This field is required."]
        elif not self.SLUG_RE.match(slug):
            errors["slug"] = [
                "Slug must be 3–63 lowercase alphanumeric characters or hyphens."
            ]
        elif Organization.objects.filter(slug=slug).exists():
            errors["slug"] = [f"The slug '{slug}' is already taken."]
        if not email:
            errors["email"] = ["This field is required."]
        elif User.objects.filter(email=email).exists():
            errors["email"] = ["An account with this email already exists."]
        if not password:
            errors["password"] = ["This field is required."]
        elif len(password) < 8:
            errors["password"] = ["Password must be at least 8 characters."]

        if errors:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Validation failed.", "fields": errors}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            org = Organization.objects.create(name=name, slug=slug, email=email, phone=phone)
            owner = User.objects.create_user(
                email=email,
                username=email,
                password=password,
                first_name=name,
                last_name="",
                user_type="org_admin",
                organization=org,
                is_active=False,
                is_email_verified=False,
            )

        # Enqueue verification email
        try:
            from common.tasks import send_email_notification
            uid = urlsafe_base64_encode(force_bytes(owner.pk))
            token = default_token_generator.make_token(owner)
            send_email_notification.delay(
                user_id=str(owner.id),
                subject="Verify your DCT account",
                template="verify_email",
                context={"uid": uid, "token": token, "org_name": org.name},
            )
        except Exception:
            pass  # Don't fail registration if email task fails

        return Response(
            {
                "detail": "Registration successful. Please check your email to verify your account.",
                "org": {"id": str(org.id), "name": org.name, "slug": org.slug},
            },
            status=status.HTTP_201_CREATED,
        )


# ── Login ─────────────────────────────────────────────────────────────────────

class LoginView(generics.GenericAPIView):
    """POST /api/auth/login/ — single endpoint for all user types."""
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        org_slug = (request.data.get("org_slug") or "").strip()

        # Lockout check
        locked, remaining = is_locked_out(email)
        if locked:
            minutes = math.ceil(remaining / 60)
            return Response(
                {"error": {"code": "ACCOUNT_LOCKED", "message": f"Account temporarily locked. Try again in {minutes} minute(s)."}},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        user = authenticate(request, username=email, password=password)
        if not user or not user.is_active:
            locked, _ = record_failed_attempt(email)
            return Response(
                {"error": {"code": "AUTHENTICATION_FAILED", "message": "Invalid credentials."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if user.user_type in ("org_admin", "org_user", "agent"):
            if not org_slug:
                return Response(
                    {"error": {"code": "VALIDATION_ERROR", "message": "Organization slug is required."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not user.organization or user.organization.slug != org_slug:
                record_failed_attempt(email)
                return Response(
                    {"error": {"code": "AUTHENTICATION_FAILED", "message": "Invalid credentials."}},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if user.organization.status != "active":
                return Response(
                    {"error": {"code": "AUTHENTICATION_FAILED", "message": "Organization account is suspended."}},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

        clear_failed_attempts(email)
        return Response(_build_jwt(user, request))


class AgentLoginView(generics.GenericAPIView):
    """POST /api/auth/agent/login/ — mobile agent login with org_slug + username."""
    permission_classes = [AllowAny]

    def post(self, request):
        org_slug = (request.data.get("org_slug") or "").strip()
        username = (request.data.get("username") or "").strip()
        password = request.data.get("password") or ""

        try:
            org = Organization.objects.get(slug=org_slug)
        except Organization.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Organization not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Lockout check
        locked, remaining = is_locked_out(username)
        if locked:
            minutes = math.ceil(remaining / 60)
            return Response(
                {"error": {"code": "ACCOUNT_LOCKED", "message": f"Account temporarily locked. Try again in {minutes} minute(s)."}},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        try:
            user = User.objects.get(username=username, organization=org, user_type="agent")
        except User.DoesNotExist:
            record_failed_attempt(username)
            return Response(
                {"error": {"code": "AUTHENTICATION_FAILED", "message": "Invalid credentials."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.check_password(password) or not user.is_active:
            record_failed_attempt(username)
            return Response(
                {"error": {"code": "AUTHENTICATION_FAILED", "message": "Invalid credentials."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if org.status != "active":
            return Response(
                {"error": {"code": "AUTHENTICATION_FAILED", "message": "Organization account is suspended."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        clear_failed_attempts(username)
        return Response(_build_jwt(user, request))


class LogoutView(generics.GenericAPIView):
    """POST /api/auth/logout/ — blacklists refresh token."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            token = RefreshToken(request.data.get("refresh"))
            token.blacklist()
        except (TokenError, Exception):
            pass
        return Response({"detail": "Logged out."}, status=status.HTTP_200_OK)


class VerifyEmailView(generics.GenericAPIView):
    """POST /api/auth/verify-email/ — activates account via signed link."""
    permission_classes = [AllowAny]

    def post(self, request):
        uidb64 = request.data.get("uid", "")
        token = request.data.get("token", "")
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)
        except (TypeError, ValueError, User.DoesNotExist):
            return Response(
                {"error": {"code": "INVALID_TOKEN", "message": "Invalid verification link."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not default_token_generator.check_token(user, token):
            return Response(
                {"error": {"code": "INVALID_TOKEN", "message": "Verification link is invalid or has expired."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.is_email_verified = True
        user.is_active = True
        user.save(update_fields=["is_email_verified", "is_active"])
        return Response({"detail": "Email verified. Account is now active."})


class ChangePasswordView(generics.GenericAPIView):
    """PUT /api/auth/change-password/"""
    permission_classes = [IsAuthenticated]

    def put(self, request):
        old_password = request.data.get("old_password", "")
        new_password = request.data.get("new_password", "")
        if not old_password or not new_password:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Both old_password and new_password are required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(new_password) < 8:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "New password must be at least 8 characters."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not request.user.check_password(old_password):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Old password is incorrect."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        return Response({"detail": "Password updated successfully."})


class ProfileView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/profile/"""
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

    def get(self, request, *args, **kwargs):
        from apps.billing.services import effective_permissions_for_user, org_plan_features

        user = request.user
        role_name = None
        role_permissions = {}
        try:
            role = user.role_assignment.role
            role_name = role.name
            role_permissions = role.permissions or {}
        except Exception:
            pass

        payload = {
            "id": str(user.id),
            "email": user.email,
            "username": user.username,
            "full_name": user.full_name,
            "phone": user.phone,
            "user_type": user.user_type,
            "is_active": user.is_active,
            "avatar": request.build_absolute_uri(user.avatar.url) if user.avatar else None,
            "role_name": role_name,
            "role_permissions": role_permissions,
        }
        if user.organization:
            payload["organization"] = {
                "id": str(user.organization.id),
                "name": user.organization.name,
                "slug": user.organization.slug,
            }
            payload["plan_features"] = org_plan_features(user.organization)
            payload["effective_permissions"] = effective_permissions_for_user(user)

        if user.user_type in ("super_admin", "sub_super_admin"):
            from apps.core.super_admin_access import effective_super_admin_permissions

            payload["super_admin_permissions"] = effective_super_admin_permissions(user)
            try:
                payload["super_admin_role_name"] = user.super_admin_role.name
            except Exception:
                payload["super_admin_role_name"] = None

        return Response(payload)

    def patch(self, request, *args, **kwargs):
        user = request.user
        allowed = ["first_name", "last_name", "phone"]
        for field in allowed:
            if field in request.data:
                setattr(user, field, request.data[field])
        # FCM device token update for agents
        if user.user_type == "agent" and "device_token" in request.data:
            AgentProfile.objects.filter(user=user).update(
                device_token=request.data["device_token"]
            )
        user.save()
        return self.get(request)


# ── Agent Management (Tasks 10.1, 10.2) ──────────────────────────────────────

class AgentViewSet(viewsets.ModelViewSet):
    """CRUD + suspend/reactivate for agents within the org."""
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("agents")]

    def get_queryset(self):
        qs = User.objects.filter(
            organization=self.request.user.organization,
            user_type="agent",
        ).select_related("agent_profile")
        status_filter = self.request.query_params.get("status")
        if status_filter == "active":
            qs = qs.filter(is_active=True)
        elif status_filter == "suspended":
            qs = qs.filter(is_active=False)
        return qs

    def get_serializer_class(self):
        from apps.accounts.serializers import UserCreateSerializer, UserSerializer
        if self.action == "create":
            return UserCreateSerializer
        return UserSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["organization"] = self.request.user.organization
        ctx["user_type"] = "agent"
        return ctx

    def create(self, request, *args, **kwargs):
        from apps.billing.services import check_plan_limit

        org = request.user.organization
        allowed, current, max_allowed = check_plan_limit(org, "max_agents")
        if not allowed:
            return Response(
                {
                    "error": {
                        "code": "PLAN_LIMIT",
                        "message": f"Agent limit reached ({current}/{max_allowed}). Upgrade your plan.",
                    }
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        agent = self.get_object()
        agent.is_active = False
        agent.save(update_fields=["is_active"])
        from common.tasks import invalidate_org_sessions
        invalidate_org_sessions.delay(str(agent.organization_id))
        return Response({"detail": "Agent suspended."})

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        agent = self.get_object()
        agent.is_active = True
        agent.save(update_fields=["is_active"])
        return Response({"detail": "Agent reactivated."})

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        agent = self.get_object()
        new_pass = request.data.get("new_password", "")
        if len(new_pass) < 8:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Password must be at least 8 characters."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        agent.set_password(new_pass)
        agent.save()
        return Response({"detail": "Password reset."})


# ── Org User Management (Task 10.3) ──────────────────────────────────────────

class OrgUserViewSet(viewsets.ModelViewSet):
    """CRUD + deactivate for org_users within the org."""
    permission_classes = [IsOrgAdmin]

    def get_queryset(self):
        return User.objects.filter(
            organization=self.request.user.organization,
            user_type="org_user",
        )

    def get_serializer_class(self):
        from apps.accounts.serializers import (
            OrgUserUpdateSerializer,
            UserCreateSerializer,
            UserSerializer,
        )
        if self.action == "create":
            return UserCreateSerializer
        if self.action in ("update", "partial_update"):
            return OrgUserUpdateSerializer
        return UserSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["organization"] = self.request.user.organization
        ctx["user_type"] = "org_user"
        return ctx

    def perform_update(self, serializer):
        instance = self.get_object()
        old_role_id = None
        try:
            old_role_id = instance.role_assignment.role_id
        except Exception:
            pass

        user = serializer.save()
        new_role_id = None
        try:
            new_role_id = user.role_assignment.role_id
        except Exception:
            pass

        if "role_id" in self.request.data and old_role_id != new_role_id:
            from apps.accounts.models import RoleChangeAuditLog
            RoleChangeAuditLog.objects.create(
                actor=self.request.user,
                target_user=user,
                tenant=self.request.user.organization,
                roles_before={"role_id": old_role_id},
                roles_after={"role_id": new_role_id},
            )

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        target = self.get_object()
        if target == request.user:
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Cannot deactivate your own account."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        # Check deactivate_admin permission for org_users
        if request.user.user_type != "org_admin":
            try:
                perms = request.user.role_assignment.role.permissions
                if not perms.get("deactivate_admin", False):
                    return Response(
                        {"error": {"code": "PERMISSION_DENIED", "message": "Insufficient permissions."}},
                        status=status.HTTP_403_FORBIDDEN,
                    )
            except Exception:
                return Response(
                    {"error": {"code": "PERMISSION_DENIED", "message": "Insufficient permissions."}},
                    status=status.HTTP_403_FORBIDDEN,
                )
        target.is_active = False
        target.save(update_fields=["is_active"])
        from common.tasks import invalidate_org_sessions
        invalidate_org_sessions.delay(str(target.organization_id))
        return Response({"detail": "User deactivated."})


# ── Admin Role Management (Task 10.4) ────────────────────────────────────────

class AdminRoleViewSet(viewsets.ModelViewSet):
    """CRUD for custom roles within the org."""
    permission_classes = [IsOrgAdmin]

    def get_queryset(self):
        from apps.accounts.models import AdminRole
        return AdminRole.objects.filter(organization=self.request.user.organization)

    def get_serializer_class(self):
        from apps.accounts.serializers import AdminRoleSerializer
        return AdminRoleSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["organization"] = self.request.user.organization
        return ctx

    def perform_create(self, serializer):
        serializer.save(organization=self.request.user.organization)
