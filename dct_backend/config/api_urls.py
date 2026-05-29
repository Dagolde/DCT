"""
API URL configuration for DCT Data Collection Platform.

A DefaultRouter handles all ViewSet endpoints.
Standalone views (auth, profile, analytics, impersonation) are registered manually.

All paths here are relative to /api/ (see config/urls.py).
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

# ---------------------------------------------------------------------------
# ViewSet imports — these modules are implemented in later tasks.
# Each import is wrapped in a try/except so the URL conf loads cleanly
# during scaffolding before the individual apps are fully implemented.
# ---------------------------------------------------------------------------

def _lazy_view(dotted_path):
    """Return a placeholder 501 view when the real view is not yet implemented."""
    from django.http import JsonResponse

    def _stub(request, *args, **kwargs):
        return JsonResponse({"detail": f"Not yet implemented: {dotted_path}"}, status=501)

    return _stub


def _import(dotted_path):
    """Import a view class/function, falling back to a stub if not available."""
    module_path, attr = dotted_path.rsplit(".", 1)
    try:
        import importlib
        module = importlib.import_module(module_path)
        return getattr(module, attr)
    except (ImportError, AttributeError):
        return _lazy_view(dotted_path)


def _view(dotted_path):
    """Return a URL-ready callable from a view class or stub function."""
    view = _import(dotted_path)
    if hasattr(view, "as_view"):
        return view.as_view()
    return view


# ---------------------------------------------------------------------------
# Router registration
# ---------------------------------------------------------------------------
router = DefaultRouter()

# ── Super Admin ──────────────────────────────────────────────────────────────
router.register(r"super-admin/organizations", _import("apps.superadmin.views.SuperAdminOrganizationViewSet"), basename="sa-orgs")
router.register(r"super-admin/users",         _import("apps.superadmin.views.SuperAdminUserViewSet"),         basename="sa-users")
router.register(r"super-admin/roles",         _import("apps.superadmin.views.SuperAdminRoleViewSet"),         basename="sa-roles")
router.register(r"super-admin/settings",      _import("apps.superadmin.views.SystemSettingsViewSet"),           basename="sa-settings")
router.register(r"super-admin/platform-users", _import("apps.superadmin.views.PlatformUserViewSet"),         basename="sa-platform-users")
router.register(r"super-admin/invoices",     _import("apps.superadmin.views.SuperAdminInvoiceViewSet"),    basename="sa-invoices")
router.register(r"super-admin/audit-logs",    _import("apps.superadmin.views.SuperAdminAuditLogViewSet"),   basename="sa-audit-logs")
router.register(r"super-admin/billing/plans", _import("apps.billing.views.BillingPlanViewSet"),               basename="sa-plans")
router.register(r"super-admin/billing/subs",  _import("apps.billing.views.OrganizationSubscriptionViewSet"),  basename="sa-subs")
router.register(r"super-admin/billing/payments", _import("apps.billing.views.SuperAdminPaymentTransactionViewSet"), basename="sa-payments")

# ── Org Admin ────────────────────────────────────────────────────────────────
router.register(r"admin/forms",         _import("apps.forms.views.FormTemplateViewSet"),      basename="admin-forms")
router.register(r"admin/submissions",   _import("apps.submissions.views.AdminSubmissionViewSet"), basename="admin-submissions")
router.register(r"admin/agents",        _import("apps.accounts.views.AgentViewSet"),           basename="admin-agents")
router.register(r"admin/users",         _import("apps.accounts.views.OrgUserViewSet"),          basename="admin-users")
router.register(r"admin/roles",         _import("apps.accounts.views.AdminRoleViewSet"),        basename="admin-roles")
router.register(r"admin/reports",       _import("apps.reports.views.AdminReportViewSet"),       basename="admin-reports")
router.register(r"admin/exports",       _import("apps.exports.views.DataExportViewSet"),        basename="admin-exports")
router.register(r"admin/agent-reports", _import("apps.reports.views.AdminAgentReportViewSet"),  basename="admin-agent-reports")

# ── Mobile Agent ─────────────────────────────────────────────────────────────
router.register(r"agent/forms",       _import("apps.forms.views.AgentFormViewSet"),        basename="agent-forms")
router.register(r"agent/submissions", _import("apps.submissions.views.AgentSubmissionViewSet"), basename="agent-submissions")
router.register(r"agent/reports",     _import("apps.reports.views.AgentReportViewSet"),    basename="agent-reports")

# ── Shared ────────────────────────────────────────────────────────────────────
router.register(r"notifications", _import("apps.notifications.views.NotificationViewSet"), basename="notifications")

# ---------------------------------------------------------------------------
# Standalone URL patterns
# ---------------------------------------------------------------------------
urlpatterns = [
    # ── Public (marketing) ────────────────────────────────────────────────────
    path("public/landing/",                   _view("apps.billing.public_views.PublicLandingView"),         name="public-landing"),

    # ── Auth ─────────────────────────────────────────────────────────────────
    path("auth/register/",        _view("apps.accounts.views.RegisterOrganizationView"), name="register"),
    path("auth/login/",           _view("apps.accounts.views.LoginView"),                name="login"),
    path("auth/logout/",          _view("apps.accounts.views.LogoutView"),               name="logout"),
    path("auth/token/refresh/",   TokenRefreshView.as_view(),                                        name="token-refresh"),
    path("auth/verify-email/",    _view("apps.accounts.views.VerifyEmailView"),          name="verify-email"),
    path("auth/change-password/", _view("apps.accounts.views.ChangePasswordView"),       name="change-password"),
    path("auth/agent/login/",     _view("apps.accounts.views.AgentLoginView"),           name="agent-login"),

    # ── Profile ───────────────────────────────────────────────────────────────
    path("profile/", _view("apps.accounts.views.ProfileView"), name="profile"),

    # ── Super Admin standalone ────────────────────────────────────────────────
    path("super-admin/analytics/",
         _view("apps.superadmin.views.SuperAdminAnalyticsView"),
         name="sa-analytics"),
    path("super-admin/billing/assign-subscription/",
         _view("apps.superadmin.views.AssignSubscriptionView"),
         name="sa-assign-subscription"),
    path("super-admin/permission-catalog/",
         _view("apps.superadmin.views.SuperAdminPermissionCatalogView"),
         name="sa-permission-catalog"),
    path("super-admin/organizations/<uuid:pk>/impersonate/",
         _view("apps.superadmin.views.ImpersonateOrgView"),
         name="sa-impersonate"),
    path("super-admin/impersonation/end/",
         _view("apps.superadmin.views.EndImpersonationView"),
         name="sa-impersonate-end"),

    # ── Org Admin standalone ──────────────────────────────────────────────────
    path("admin/analytics/",             _view("apps.analytics.views.AdminAnalyticsView"),           name="admin-analytics"),
    path("admin/analytics/per-form/",    _view("apps.analytics.views.PerFormAnalyticsView"),         name="admin-analytics-per-form"),
    path("admin/analytics/per-agent/",   _view("apps.analytics.views.PerAgentAnalyticsView"),        name="admin-analytics-per-agent"),
    path("admin/analytics/time-series/", _view("apps.analytics.views.TimeSeriesAnalyticsView"),      name="admin-analytics-time-series"),

    # ── Imports ───────────────────────────────────────────────────────────────
    path("admin/imports/",              _view("apps.exports.views.DataImportView"),                  name="admin-imports"),
    path("admin/imports/<uuid:pk>/result/", _view("apps.exports.views.DataImportResultView"),        name="admin-import-result"),

    # ── Org Settings ──────────────────────────────────────────────────────────
    path("admin/profile/",                    _view("apps.tenants.views.OrgProfileView"),                name="admin-profile"),
    path("admin/notification-preferences/",   _view("apps.tenants.views.NotificationPreferenceView"),   name="admin-notif-prefs"),
    path("admin/data-retention/",             _view("apps.tenants.views.DataRetentionView"),             name="admin-data-retention"),

    # ── Paystack Billing ──────────────────────────────────────────────────────
    path("billing/initiate/",                 _view("apps.billing.payment_views.InitiatePaymentView"),   name="billing-initiate"),
    path("billing/verify/<str:reference>/",   _view("apps.billing.payment_views.VerifyPaymentView"),     name="billing-verify"),
    path("billing/webhook/",                  _view("apps.billing.payment_views.PaystackWebhookView"),   name="billing-webhook"),
    path("billing/subscription/",             _view("apps.billing.payment_views.SubscriptionStatusView"), name="billing-subscription"),
    path("billing/cancel/",                   _view("apps.billing.payment_views.CancelSubscriptionView"), name="billing-cancel"),
    path("billing/invoices/",                 _view("apps.billing.payment_views.InvoiceListView"),        name="billing-invoices"),
    path("billing/plans/",                      _view("apps.billing.views.OrgBillingPlansView"),            name="billing-plans"),
    path("billing/feature-catalog/",          _view("apps.billing.views.FeatureCatalogView"),             name="billing-feature-catalog"),

    # ── Router URLs ───────────────────────────────────────────────────────────
    path("", include(router.urls)),
]
