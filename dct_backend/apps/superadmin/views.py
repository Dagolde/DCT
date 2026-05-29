from datetime import timedelta

from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.billing.models import Invoice
from apps.billing.views import OrganizationSubscriptionSerializer
from apps.core.models import SystemSettings, SuperAdminRole
from apps.core.views import SystemSettingsSerializer
from apps.superadmin.role_serializers import SuperAdminRoleSerializer
from apps.submissions.models import FormSubmission
from apps.superadmin.models import ImpersonationSession
from apps.tenants.models import Organization
from apps.tenants.services import get_org_admin
from common.permissions import IsSubSuperAdmin, IsSuperAdmin

from .serializers import (
    AssignSubscriptionSerializer,
    AuditLogSerializer,
    InvoiceSerializer,
    OrgAdminPasswordSerializer,
    OrgCreateSerializer,
    OrgDetailSerializer,
    OrgListSerializer,
    PlatformUserSerializer,
    SubAdminCreateSerializer,
    SuperAdminUserSerializer,
)


class SuperAdminOrganizationViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = Organization.objects.all().order_by("-created_at")

    def get_serializer_class(self):
        if self.action == "create":
            return OrgCreateSerializer
        if self.action in ("retrieve", "update", "partial_update"):
            return OrgDetailSerializer
        return OrgListSerializer

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        org = self.get_object()
        org.status = "suspended"
        org.save(update_fields=["status"])
        from common.tasks import invalidate_org_sessions
        invalidate_org_sessions.delay(str(org.id))
        return Response({"detail": "Organization suspended."})

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        org = self.get_object()
        org.status = "active"
        org.save(update_fields=["status"])
        return Response({"detail": "Organization reactivated."})

    def destroy(self, request, *args, **kwargs):
        org = self.get_object()
        confirm_name = request.data.get("confirm_name", "")
        if confirm_name != org.name:
            return Response(
                {
                    "error": {
                        "code": "CONFIRMATION_REQUIRED",
                        "message": "Type the organization name to confirm deletion.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        org.status = "deleted"
        org.save(update_fields=["status"])
        return Response({"detail": "Organization deleted."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def impersonate(self, request, pk=None):
        org = self.get_object()
        if org.status != "active":
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Cannot impersonate a suspended org."}},
                status=400,
            )
        admin = get_org_admin(org)
        if not admin:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "No active admin found."}},
                status=404,
            )
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(admin)
        refresh["impersonation"] = True
        refresh["impersonating_super_admin_id"] = str(request.user.id)
        refresh["tenant_id"] = str(org.id)
        access = refresh.access_token
        ImpersonationSession.objects.create(
            super_admin=request.user,
            organization=org,
            token_jti=str(access["jti"]),
            expires_at=timezone.now() + timedelta(hours=2),
        )
        return Response({"access": str(access), "refresh": str(refresh)})

    @action(detail=True, methods=["post"], url_path="reset-admin-password")
    def reset_admin_password(self, request, pk=None):
        org = self.get_object()
        admin = get_org_admin(org)
        if not admin:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "No org admin for this organization."}},
                status=404,
            )
        ser = OrgAdminPasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        admin.set_password(ser.validated_data["password"])
        admin.save(update_fields=["password"])
        return Response({"detail": "Org admin password updated."})


class SuperAdminAnalyticsView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        from django.core.cache import cache
        from apps.forms.models import FormTemplate

        cached = cache.get("sa_analytics_v2")
        if cached:
            return Response(cached)
        data = {
            "total_organizations": Organization.objects.count(),
            "active_organizations": Organization.objects.filter(status="active").count(),
            "suspended_organizations": Organization.objects.filter(status="suspended").count(),
            "total_agents": User.objects.filter(user_type="agent").count(),
            "total_submissions": FormSubmission.objects.count(),
            "total_forms": FormTemplate.objects.count(),
            "total_platform_users": User.objects.count(),
            "sub_super_admins": User.objects.filter(user_type="sub_super_admin", is_active=True).count(),
            "new_orgs_this_month": Organization.objects.filter(
                created_at__month=timezone.now().month,
                created_at__year=timezone.now().year,
            ).count(),
        }
        cache.set("sa_analytics_v2", data, timeout=60)
        return Response(data)


class SuperAdminUserViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = User.objects.filter(
        user_type__in=["super_admin", "sub_super_admin"]
    ).select_related("super_admin_role").order_by("-created_at")

    def get_serializer_class(self):
        if self.action == "create":
            return SubAdminCreateSerializer
        return SuperAdminUserSerializer

    def perform_create(self, serializer):
        serializer.save()

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user == request.user:
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Cannot deactivate yourself."}},
                status=403,
            )
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response({"detail": "User deactivated."})


class PlatformUserViewSet(viewsets.ReadOnlyModelViewSet):
    """All users on the platform (read-only)."""
    permission_classes = [IsSuperAdmin]
    serializer_class = PlatformUserSerializer

    def get_queryset(self):
        qs = User.objects.select_related("organization").order_by("-created_at")
        user_type = self.request.query_params.get("user_type")
        org_id = self.request.query_params.get("organization")
        search = self.request.query_params.get("search", "").strip()
        if user_type:
            qs = qs.filter(user_type=user_type)
        if org_id:
            qs = qs.filter(organization_id=org_id)
        if search:
            qs = qs.filter(email__icontains=search)
        return qs


class SuperAdminInvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = InvoiceSerializer
    queryset = Invoice.objects.select_related("organization", "plan").order_by("-created_at")


class SuperAdminAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        return AuditLog.objects.select_related("actor", "organization").order_by("-created_at")


class AssignSubscriptionView(APIView):
    """POST /api/super-admin/billing/assign-subscription/"""
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        ser = AssignSubscriptionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        sub = ser.save(super_admin=request.user)
        return Response(
            OrganizationSubscriptionSerializer(sub).data,
            status=status.HTTP_200_OK,
        )


class SystemSettingsViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = SystemSettingsSerializer
    queryset = SystemSettings.objects.all()


class SuperAdminPermissionCatalogView(APIView):
    """GET /api/super-admin/permission-catalog/"""
    permission_classes = [IsSubSuperAdmin]

    def get(self, request):
        from apps.core.super_admin_catalog import super_admin_permission_catalog_response

        return Response(super_admin_permission_catalog_response())


class SuperAdminRoleViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = SuperAdminRoleSerializer
    queryset = SuperAdminRole.objects.all()


class ImpersonateOrgView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk=None):
        try:
            org = Organization.objects.get(pk=pk)
        except Organization.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Organization not found."}},
                status=404,
            )
        if org.status != "active":
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Cannot impersonate a suspended org."}},
                status=400,
            )
        admin = get_org_admin(org)
        if not admin:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "No active admin found."}},
                status=404,
            )
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(admin)
        refresh["impersonation"] = True
        refresh["impersonating_super_admin_id"] = str(request.user.id)
        refresh["tenant_id"] = str(org.id)
        access = refresh.access_token
        ImpersonationSession.objects.create(
            super_admin=request.user,
            organization=org,
            token_jti=str(access["jti"]),
            expires_at=timezone.now() + timedelta(hours=2),
        )
        return Response({"access": str(access), "refresh": str(refresh)})


class EndImpersonationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            from rest_framework_simplejwt.tokens import AccessToken

            token_str = request.META.get("HTTP_AUTHORIZATION", "").split(" ")[-1]
            token = AccessToken(token_str)
            jti = token.get("jti")
            if jti:
                ImpersonationSession.objects.filter(token_jti=jti).update(ended_at=timezone.now())
        except Exception:
            pass
        return Response({"detail": "Impersonation session ended."})
