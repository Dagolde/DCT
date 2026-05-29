# Design Document: DCT Data Collection Platform

## Overview

DCT (Data Collection Tool) is a multi-tenant SaaS platform for structured field data collection. It is modeled after tools like ODK and KoboCollect but extends them with role-based access control, live analytics, AI-powered report generation, an offline-first mobile experience, and a billing system.

The platform serves three user tiers:
- **Super Admin** — manages the entire platform (organizations, billing, impersonation, platform analytics)
- **Org Admin** — manages their tenant (forms, agents, submissions, analytics, reports, settings)
- **Field Agent** — uses the Flutter mobile app for offline-first data collection and sync

### Key Design Goals

1. **Multi-tenancy with strict data isolation** — shared PostgreSQL schema with `tenant_id` on every table; no cross-tenant data leakage
2. **Offline-first mobile** — Flutter app with Drift/SQLite local store, sync queue, exponential backoff, and client-generated UUID deduplication
3. **Real-time analytics** — Django Channels WebSocket push on new submission sync
4. **Async heavy lifting** — Celery + Redis for exports, AI report generation, notifications, and archival
5. **Security by default** — Argon2 password hashing, JWT with blacklisting, rate limiting, input sanitization, TLS

---

## Architecture

### High-Level System Architecture

```mermaid
graph TB
    subgraph Clients
        WEB[Web Dashboard\nNext.js / React]
        MOB[Flutter Mobile App\nDrift SQLite]
    end

    subgraph Backend["Backend (Django + DRF)"]
        API[REST API\nDjango REST Framework]
        WS[WebSocket Server\nDjango Channels]
        WORKER[Celery Workers]
    end

    subgraph Data
        PG[(PostgreSQL\nMulti-tenant)]
        REDIS[(Redis\nCache + Broker)]
        S3[Object Storage\nS3 / MinIO]
    end

    subgraph External
        GROK[Grok AI API]
        FCM[Firebase Cloud Messaging]
        EMAIL[SendGrid / SMTP]
    end

    WEB -->|HTTPS REST| API
    WEB -->|WSS| WS
    MOB -->|HTTPS REST| API
    API --> PG
    API --> REDIS
    WS --> REDIS
    WORKER --> PG
    WORKER --> REDIS
    WORKER --> GROK
    WORKER --> FCM
    WORKER --> EMAIL
    WORKER --> S3
    API --> S3
```

### Django Application Structure

```
dct_backend/
├── config/                    # Django settings, ASGI/WSGI, URL root
│   ├── settings/
│   │   ├── base.py
│   │   ├── development.py
│   │   └── production.py
│   ├── asgi.py                # Channels ASGI entry point
│   ├── urls.py                # Root URL conf → api/
│   └── api_urls.py            # All API routes (router + standalone views)
├── apps/
│   ├── core/                  # SystemSettings, SuperAdminRole
│   ├── tenants/               # Organization (tenant) management
│   ├── accounts/              # User, AdminRole, UserRole, AgentProfile
│   ├── forms/                 # FormTemplate, FormAssignment
│   ├── submissions/           # FormSubmission, SubmissionReview, SubmissionAttachment
│   ├── analytics/             # Aggregation views, WebSocket consumers
│   ├── reports/               # AgentReport, AdminReport (Grok AI)
│   ├── exports/               # DataExport async jobs
│   ├── notifications/         # Notification, NotificationPreference
│   ├── billing/               # BillingPlan, OrganizationSubscription, Invoice
│   ├── audit/                 # AuditLog, RoleChangeAuditLog
│   └── superadmin/            # ImpersonationSession, super admin views
├── common/
│   ├── middleware.py          # TenantMiddleware, impersonation detection
│   ├── permissions.py         # IsSuperAdmin, IsOrgAdmin, IsAgent, HasRolePermission
│   ├── pagination.py
│   ├── tasks.py               # All Celery tasks
│   └── validators.py
└── celery.py
```

### Request Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant MW as TenantMiddleware
    participant API as DRF View
    participant RBAC as Permission Class
    participant DB as PostgreSQL

    C->>MW: HTTP Request + JWT
    MW->>MW: Decode JWT, extract tenant_id + user_id
    MW->>API: Attach request.tenant, request.user
    API->>RBAC: check_permissions(request, view)
    RBAC-->>API: Allowed / 403
    API->>DB: Queryset filtered by tenant_id
    DB-->>API: Tenant-scoped data
    API-->>C: Response
```

---

## Components and Interfaces

### 1. Tenant Middleware

Every incoming request passes through `TenantMiddleware`, which:
1. Decodes the JWT and extracts `tenant_id`, `user_id`, and `role`
2. Resolves the `Organization` object and attaches it to `request.tenant`
3. For impersonation tokens, attaches `request.is_impersonation = True` and `request.impersonating_super_admin_id`
4. Rejects requests with mismatched or missing tenant context with HTTP 403

```python
# common/middleware.py
class TenantMiddleware(MiddlewareMixin):
    def process_request(self, request):
        token = extract_bearer_token(request)
        if token:
            payload = decode_jwt(token)
            request.tenant = Organization.objects.get(id=payload['tenant_id'])
            request.user = User.objects.get(id=payload['user_id'])
            request.is_impersonation = payload.get('impersonation', False)
```

### 2. RBAC Permission Classes

DRF permission classes enforce role-based access at the view level. Permissions are stored as a JSON dict on the `AdminRole` model (e.g. `{"forms": true, "analytics": false}`).

```python
# common/permissions.py
from rest_framework.permissions import BasePermission

class IsSuperAdmin(BasePermission):
    """Only super_admin user type."""
    def has_permission(self, request, view):
        return (request.user and request.user.is_authenticated
                and request.user.user_type == "super_admin")

class IsOrgAdmin(BasePermission):
    """Only org_admin (full admin) of an active organization."""
    def has_permission(self, request, view):
        return (request.user and request.user.is_authenticated
                and request.user.user_type == "org_admin"
                and request.user.organization
                and request.user.organization.status == "active")

class IsOrgAdminOrUser(BasePermission):
    """org_admin or org_user with any role assignment."""
    def has_permission(self, request, view):
        return (request.user and request.user.is_authenticated
                and request.user.user_type in ("org_admin", "org_user")
                and request.user.organization
                and request.user.organization.status == "active")

class IsAgent(BasePermission):
    """Only agents of an active organization."""
    def has_permission(self, request, view):
        return (request.user and request.user.is_authenticated
                and request.user.user_type == "agent"
                and request.user.organization
                and request.user.organization.status == "active")

def HasRolePermission(section: str):
    """
    Factory permission for org_users.
    org_admin always passes. org_user must have section=True in their role.

    Usage:
        permission_classes = [IsOrgAdminOrUser, HasRolePermission("forms")]
    """
    class _Permission(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            if not user or not user.is_authenticated:
                return False
            if user.user_type == "org_admin":
                return True
            try:
                return user.role_assignment.role.permissions.get(section, False)
            except Exception:
                return False
    return _Permission
```

Built-in roles and their permission keys:

| Role | Permission keys |
|---|---|
| Owner (org_admin) | All — bypasses HasRolePermission check |
| Manager | forms, submissions, agents, analytics, reports, exports |
| Data_Reviewer | submissions, exports |
| Analytics_Viewer | analytics |
| Agent_Manager | agents |

### 3. REST API Endpoint Structure

Root URL conf routes everything under `/api/`. A `DefaultRouter` handles ViewSet endpoints; standalone views are registered manually.

```python
# config/urls.py
urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include("config.api_urls")),
]

# config/api_urls.py
router = DefaultRouter()

# ── Super Admin ──────────────────────────────────────────────
router.register(r"super-admin/organizations", SuperAdminOrganizationViewSet,  basename="sa-orgs")
router.register(r"super-admin/users",         SuperAdminUserViewSet,           basename="sa-users")
router.register(r"super-admin/roles",         SuperAdminRoleViewSet,           basename="sa-roles")
router.register(r"super-admin/settings",      SystemSettingsViewSet,           basename="sa-settings")
router.register(r"super-admin/billing/plans", BillingPlanViewSet,              basename="sa-plans")
router.register(r"super-admin/billing/subs",  OrganizationSubscriptionViewSet, basename="sa-subs")

# ── Org Admin ────────────────────────────────────────────────
router.register(r"admin/forms",         FormTemplateViewSet,      basename="admin-forms")
router.register(r"admin/submissions",   AdminSubmissionViewSet,   basename="admin-submissions")
router.register(r"admin/agents",        AgentViewSet,             basename="admin-agents")
router.register(r"admin/users",         OrgUserViewSet,           basename="admin-users")
router.register(r"admin/roles",         AdminRoleViewSet,         basename="admin-roles")
router.register(r"admin/reports",       AdminReportViewSet,       basename="admin-reports")
router.register(r"admin/exports",       DataExportViewSet,        basename="admin-exports")
router.register(r"admin/agent-reports", AdminAgentReportViewSet,  basename="admin-agent-reports")

# ── Mobile Agent ─────────────────────────────────────────────
router.register(r"agent/forms",       AgentFormViewSet,       basename="agent-forms")
router.register(r"agent/submissions", AgentSubmissionViewSet, basename="agent-submissions")
router.register(r"agent/reports",     AgentReportViewSet,     basename="agent-reports")

# ── Shared ───────────────────────────────────────────────────
router.register(r"notifications", NotificationViewSet, basename="notifications")

urlpatterns = [
    # Auth
    path("auth/register/",        RegisterOrganizationView.as_view(), name="register"),
    path("auth/login/",           LoginView.as_view(),                name="login"),
    path("auth/logout/",          LogoutView.as_view(),               name="logout"),
    path("auth/token/refresh/",   TokenRefreshView.as_view(),         name="token-refresh"),
    path("auth/verify-email/",    VerifyEmailView.as_view(),          name="verify-email"),
    path("auth/change-password/", ChangePasswordView.as_view(),       name="change-password"),
    path("auth/agent/login/",     AgentLoginView.as_view(),           name="agent-login"),

    # Profile (all user types)
    path("profile/", ProfileView.as_view(), name="profile"),

    # Super Admin standalone
    path("super-admin/analytics/",                          SuperAdminAnalyticsView.as_view(),  name="sa-analytics"),
    path("super-admin/organizations/<uuid:pk>/impersonate/", ImpersonateOrgView.as_view(),       name="sa-impersonate"),
    path("super-admin/impersonation/end/",                  EndImpersonationView.as_view(),      name="sa-impersonate-end"),

    # Org Admin standalone
    path("admin/analytics/", AdminAnalyticsView.as_view(), name="admin-analytics"),

    # Router URLs
    path("", include(router.urls)),
]
```

**Full endpoint reference:**

```
# Auth
POST   /api/auth/register/
POST   /api/auth/login/
POST   /api/auth/logout/
POST   /api/auth/token/refresh/
POST   /api/auth/verify-email/
POST   /api/auth/change-password/
POST   /api/auth/agent/login/
GET    /api/profile/

# Super Admin
GET    /api/super-admin/organizations/
POST   /api/super-admin/organizations/
GET    /api/super-admin/organizations/{id}/
PATCH  /api/super-admin/organizations/{id}/
POST   /api/super-admin/organizations/{id}/suspend/
POST   /api/super-admin/organizations/{id}/reactivate/
DELETE /api/super-admin/organizations/{id}/
POST   /api/super-admin/organizations/{id}/impersonate/
POST   /api/super-admin/impersonation/end/
GET    /api/super-admin/analytics/
GET    /api/super-admin/users/
POST   /api/super-admin/users/
PATCH  /api/super-admin/users/{id}/
POST   /api/super-admin/users/{id}/deactivate/
GET    /api/super-admin/roles/
POST   /api/super-admin/roles/
PATCH  /api/super-admin/roles/{id}/
GET    /api/super-admin/settings/
PATCH  /api/super-admin/settings/{id}/
GET    /api/super-admin/billing/plans/
POST   /api/super-admin/billing/plans/
PATCH  /api/super-admin/billing/plans/{id}/
GET    /api/super-admin/billing/subs/
POST   /api/super-admin/billing/subs/
PATCH  /api/super-admin/billing/subs/{id}/

# Org Admin — Forms
GET    /api/admin/forms/
POST   /api/admin/forms/
GET    /api/admin/forms/{id}/
PUT    /api/admin/forms/{id}/
DELETE /api/admin/forms/{id}/
POST   /api/admin/forms/{id}/publish/
POST   /api/admin/forms/{id}/unpublish/
POST   /api/admin/forms/{id}/duplicate/

# Org Admin — Submissions
GET    /api/admin/submissions/          # paginated, filterable
GET    /api/admin/submissions/{id}/
POST   /api/admin/submissions/{id}/accept/
POST   /api/admin/submissions/{id}/reject/
POST   /api/admin/submissions/bulk-sync/

# Org Admin — Agents
GET    /api/admin/agents/
POST   /api/admin/agents/
GET    /api/admin/agents/{id}/
PATCH  /api/admin/agents/{id}/
POST   /api/admin/agents/{id}/suspend/
POST   /api/admin/agents/{id}/reactivate/

# Org Admin — Users & Roles
GET    /api/admin/users/
POST   /api/admin/users/
PATCH  /api/admin/users/{id}/
POST   /api/admin/users/{id}/deactivate/
GET    /api/admin/roles/
POST   /api/admin/roles/
PATCH  /api/admin/roles/{id}/
DELETE /api/admin/roles/{id}/

# Org Admin — Analytics
GET    /api/admin/analytics/            # summary counters
GET    /api/admin/analytics/per-form/
GET    /api/admin/analytics/per-agent/
GET    /api/admin/analytics/time-series/
WS     /ws/analytics/                   # WebSocket live updates

# Org Admin — Reports
GET    /api/admin/reports/
POST   /api/admin/reports/              # trigger Grok AI generation
GET    /api/admin/reports/{id}/

# Org Admin — Exports
GET    /api/admin/exports/
POST   /api/admin/exports/
GET    /api/admin/exports/{id}/
POST   /api/admin/imports/
GET    /api/admin/imports/{id}/result/

# Org Admin — Agent Reports (issue reports)
GET    /api/admin/agent-reports/
GET    /api/admin/agent-reports/{id}/
PATCH  /api/admin/agent-reports/{id}/status/

# Mobile Agent
GET    /api/agent/forms/                # published forms for agent's tenant
GET    /api/agent/forms/{id}/           # form detail + schema
POST   /api/agent/submissions/          # single submission sync
POST   /api/agent/submissions/bulk/     # bulk offline sync
GET    /api/agent/submissions/          # agent's own submissions
GET    /api/agent/submissions/{id}/
POST   /api/agent/reports/              # create issue report
GET    /api/agent/reports/              # agent's own issue reports
GET    /api/agent/reports/{id}/

# Shared
GET    /api/notifications/
POST   /api/notifications/{id}/read/
POST   /api/notifications/read-all/
```

### 4. WebSocket Consumer (Live Analytics)

Django Channels routes WebSocket connections to `AnalyticsConsumer`. On new submission sync, the submission view sends a message to the tenant's channel group via Redis channel layer.

```python
# analytics/consumers.py
class AnalyticsConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        tenant_id = self.scope['user'].tenant_id
        self.group_name = f'analytics_{tenant_id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def analytics_update(self, event):
        await self.send(text_data=json.dumps(event['data']))
```

When a submission is synced:
```python
# submissions/views.py (after saving submission)
async_to_sync(channel_layer.group_send)(
    f'analytics_{tenant_id}',
    {'type': 'analytics.update', 'data': updated_counters}
)
```

### 5. Celery Task Queue

All tasks live in `common/tasks.py`. Celery Beat schedules periodic tasks.

```python
# common/tasks.py
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
import pandas as pd
from io import BytesIO
import boto3, uuid, json

# ── Export ────────────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_data_export(self, export_id: str):
    """
    1. Pull submissions from DB using export filters
    2. Flatten JSON data into rows with pandas
    3. Export to CSV / Excel / JSON
    4. Upload to S3/R2 with 24-hour presigned URL
    5. Update DataExport record and email the requester
    """
    from apps.exports.models import DataExport
    from apps.submissions.models import FormSubmission
    from django.conf import settings

    export = DataExport.objects.get(id=export_id)
    export.status = "processing"
    export.save(update_fields=["status"])

    try:
        qs = FormSubmission.objects.filter(organization=export.organization)
        f = export.filters
        if f.get("form_id"):      qs = qs.filter(form_id=f["form_id"])
        if f.get("date_from"):    qs = qs.filter(submitted_at__date__gte=f["date_from"])
        if f.get("date_to"):      qs = qs.filter(submitted_at__date__lte=f["date_to"])
        if f.get("status") and f["status"] != "all":
                                  qs = qs.filter(status=f["status"])
        if f.get("agent_ids"):    qs = qs.filter(agent_id__in=f["agent_ids"])

        rows = []
        for sub in qs.select_related("agent", "form"):
            row = {
                "submission_id": str(sub.id),
                "form":          sub.form.title,
                "agent":         sub.agent.full_name,
                "status":        sub.status,
                "submitted_at":  sub.submitted_at,
                "latitude":      sub.latitude,
                "longitude":     sub.longitude,
            }
            row.update(sub.data)   # flatten field answers
            rows.append(row)

        df = pd.DataFrame(rows)
        buffer = BytesIO()

        if export.format == "csv":
            df.to_csv(buffer, index=False)
            content_type, ext = "text/csv", "csv"
        elif export.format == "xlsx":
            with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                df.to_excel(writer, index=False, sheet_name="Submissions")
            content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ext = "xlsx"
        else:
            buffer.write(json.dumps(rows, default=str).encode())
            content_type, ext = "application/json", "json"

        buffer.seek(0)
        file_key = f"exports/{export.organization.slug}/{uuid.uuid4()}.{ext}"

        s3 = boto3.client(
            "s3",
            endpoint_url=settings.R2_ENDPOINT_URL,
            aws_access_key_id=settings.R2_ACCESS_KEY,
            aws_secret_access_key=settings.R2_SECRET_KEY,
        )
        s3.upload_fileobj(buffer, settings.R2_BUCKET_NAME, file_key,
                          ExtraArgs={"ContentType": content_type})

        file_url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.R2_BUCKET_NAME, "Key": file_key},
            ExpiresIn=3600 * 24,
        )

        export.status    = "ready"
        export.file_url  = file_url
        export.row_count = len(rows)
        export.expires_at = timezone.now() + timedelta(hours=24)
        export.save()

        # Email the requester
        send_email_notification.delay(
            user_id=str(export.requested_by_id),
            subject="Your DCT export is ready",
            template="export_ready",
            context={"download_url": file_url, "expires_in": "24 hours"},
        )

    except Exception as exc:
        export.status = "failed"
        export.error_message = str(exc)
        export.save(update_fields=["status", "error_message"])
        raise self.retry(exc=exc)


# ── Push Notifications ────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def send_push_notification(self, user_id: str, title: str, message: str,
                            notification_id: str = None):
    """
    Sends FCM push via firebase-admin SDK (HTTP v1 API).
    Updates Notification.status on success/failure.
    """
    from firebase_admin import messaging
    from apps.accounts.models import AgentProfile
    from apps.notifications.models import Notification

    try:
        profile = AgentProfile.objects.get(user_id=user_id)
        if not profile.device_token:
            return

        msg = messaging.Message(
            notification=messaging.Notification(title=title, body=message),
            token=profile.device_token,
        )
        messaging.send(msg)

        if notification_id:
            Notification.objects.filter(id=notification_id).update(
                status="sent", last_attempted_at=timezone.now()
            )

    except Exception as exc:
        if notification_id:
            from apps.notifications.models import Notification
            notif = Notification.objects.get(id=notification_id)
            notif.retry_count += 1
            notif.last_attempted_at = timezone.now()
            if notif.retry_count >= 3:
                notif.status = "permanently_failed"
            notif.save(update_fields=["retry_count", "last_attempted_at", "status"])
        raise self.retry(exc=exc)


# ── Email Notifications ───────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_email_notification(self, user_id: str, subject: str,
                             template: str, context: dict):
    """Sends transactional email via SendGrid / SMTP."""
    from django.core.mail import send_mail
    from django.template.loader import render_to_string
    from apps.accounts.models import User

    try:
        user = User.objects.get(id=user_id)
        body = render_to_string(f"emails/{template}.html", context)
        send_mail(subject, "", None, [user.email], html_message=body)
    except Exception as exc:
        raise self.retry(exc=exc)


# ── AI Report Generation ──────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_ai_report(self, report_id: str):
    """
    1. Load AdminReport + filters
    2. Fetch accepted submissions for the selected form/date range
    3. Build structured prompt
    4. Call Grok AI API (30s timeout)
    5. Save generated content to AdminReport
    """
    from apps.reports.models import AdminReport
    from apps.submissions.models import FormSubmission
    from django.conf import settings
    import requests as http_requests

    report = AdminReport.objects.get(id=report_id)
    try:
        f = report.filters
        qs = FormSubmission.objects.filter(
            organization=report.organization,
            status="accepted",
        )
        if f.get("form_id"):   qs = qs.filter(form_id=f["form_id"])
        if f.get("date_from"): qs = qs.filter(submitted_at__date__gte=f["date_from"])
        if f.get("date_to"):   qs = qs.filter(submitted_at__date__lte=f["date_to"])

        if not qs.exists():
            report.content = ""
            report.is_generated = False
            report.save(update_fields=["content", "is_generated"])
            return

        submissions_data = list(qs.values("id", "data", "submitted_at", "agent__first_name"))
        prompt = (
            f"Generate a {report.report_type} report for the following "
            f"data collection submissions:\n\n"
            f"{json.dumps(submissions_data, default=str)}\n\n"
            f"Report title: {report.title}"
        )
        report.prompt_used = prompt
        report.save(update_fields=["prompt_used"])

        response = http_requests.post(
            "https://api.x.ai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.GROK_API_KEY}"},
            json={"model": "grok-3", "messages": [{"role": "user", "content": prompt}]},
            timeout=30,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]

        report.content      = content
        report.is_generated = True
        report.generated_at = timezone.now()
        report.save(update_fields=["content", "is_generated", "generated_at"])

    except Exception as exc:
        report.is_generated = False
        report.save(update_fields=["is_generated"])
        raise self.retry(exc=exc)


# ── Periodic Tasks (Celery Beat) ──────────────────────────────

@shared_task
def archive_expired_submissions():
    """Daily: archive submissions older than org's data_retention_days."""
    from apps.tenants.models import Organization
    from apps.submissions.models import FormSubmission

    for org in Organization.objects.filter(
        status="active", data_retention_days__isnull=False
    ):
        cutoff = timezone.now() - timedelta(days=org.data_retention_days)
        FormSubmission.objects.filter(
            organization=org,
            submitted_at__lt=cutoff,
            is_archived=False,
        ).update(is_archived=True)


@shared_task
def cleanup_expired_exports():
    """Hourly: delete expired export files from S3/R2 and mark records expired."""
    from apps.exports.models import DataExport
    from django.conf import settings

    expired = DataExport.objects.filter(
        expires_at__lt=timezone.now(), status="ready"
    )
    s3 = boto3.client(
        "s3",
        endpoint_url=settings.R2_ENDPOINT_URL,
        aws_access_key_id=settings.R2_ACCESS_KEY,
        aws_secret_access_key=settings.R2_SECRET_KEY,
    )
    for export in expired:
        if export.file_url:
            try:
                key = export.file_url.split(settings.R2_BUCKET_NAME + "/")[-1].split("?")[0]
                s3.delete_object(Bucket=settings.R2_BUCKET_NAME, Key=key)
            except Exception:
                pass
    expired.update(file_url="", status="expired", error_message="Link expired")


@shared_task
def invalidate_org_sessions(organization_id: str):
    """
    Called when an org is suspended.
    Bulk-blacklists all outstanding refresh tokens for the org's users.
    """
    from apps.accounts.models import User
    from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken

    user_ids = User.objects.filter(
        organization_id=organization_id
    ).values_list("id", flat=True)

    tokens = OutstandingToken.objects.filter(user_id__in=user_ids)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=t) for t in tokens],
        ignore_conflicts=True,
    )


@shared_task
def refresh_analytics_cache():
    """Every 60s: pre-aggregate submission counters to Redis for fast dashboard reads."""
    from apps.tenants.models import Organization
    from apps.submissions.models import FormSubmission
    from django.core.cache import cache
    from django.db.models import Count

    for org in Organization.objects.filter(status="active"):
        counts = FormSubmission.objects.filter(
            organization=org, is_archived=False
        ).values("status").annotate(total=Count("id"))

        summary = {row["status"]: row["total"] for row in counts}
        cache.set(f"analytics_summary_{org.id}", summary, timeout=120)
```

**Celery Beat schedule (`config/settings/base.py`):**

```python
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    "archive-expired-submissions": {
        "task": "common.tasks.archive_expired_submissions",
        "schedule": crontab(hour=2, minute=0),   # daily at 02:00
    },
    "cleanup-expired-exports": {
        "task": "common.tasks.cleanup_expired_exports",
        "schedule": crontab(minute=0),            # every hour
    },
    "refresh-analytics-cache": {
        "task": "common.tasks.refresh_analytics_cache",
        "schedule": 60.0,                         # every 60 seconds
    },
}
```

---

## Data Models

### Core Models

```python
# tenants/models.py
class Organization(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=63, unique=True)
    owner_email = models.EmailField()
    status = models.CharField(choices=['active','suspended','deleted'], default='active')
    logo = models.FileField(upload_to='org_logos/', null=True)
    contact_email = models.EmailField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    billing_plan = models.ForeignKey('billing.Plan', null=True, on_delete=models.SET_NULL)
    billing_cycle_start = models.DateField(null=True)
    billing_cycle_end = models.DateField(null=True)
    data_retention_days = models.PositiveIntegerField(null=True)  # 1-3650

# users/models.py
class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid4)
    tenant = models.ForeignKey(Organization, null=True, on_delete=models.CASCADE)
    email = models.EmailField(unique=True, null=True)
    username = models.CharField(max_length=50, null=True)
    full_name = models.CharField(max_length=100)
    user_type = models.CharField(choices=['super_admin','sub_super_admin','org_admin','agent'])
    is_active = models.BooleanField(default=True)
    is_email_verified = models.BooleanField(default=False)
    fcm_token = models.TextField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(null=True)

class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    tenant = models.ForeignKey(Organization, null=True, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    is_builtin = models.BooleanField(default=False)
    permissions = models.JSONField(default=list)  # ['forms.manage', 'submissions.review', ...]

class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='roles')
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    assigned_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='+')

    class Meta:
        unique_together = ('user', 'role')

class RoleChangeAuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='+')
    target_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE)
    roles_before = models.JSONField()
    roles_after = models.JSONField()
    timestamp = models.DateTimeField(auto_now_add=True)
```

### Form and Submission Models

```python
# forms/models.py
class Form(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE)
    title = models.CharField(max_length=100)
    status = models.CharField(choices=['draft','published','unpublished'], default='draft')
    field_schema = models.JSONField(default=list)  # ordered list of FieldDefinition dicts
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    submission_count = models.PositiveIntegerField(default=0)

# Field definition stored in field_schema JSON:
# {
#   "id": "uuid",
#   "type": "short_text|long_text|number|date|single_choice|multiple_choice|file_upload|gps|image",
#   "label": "string",
#   "required": true|false,
#   "order": 0,
#   "options": ["opt1", "opt2"],   # for choice fields
#   "validation": { "min": 0, "max": 100 }  # for number fields
# }

# submissions/models.py
class Submission(models.Model):
    id = models.UUIDField(primary_key=True)  # client-generated for deduplication
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE)
    form = models.ForeignKey(Form, on_delete=models.CASCADE)
    agent = models.ForeignKey(User, on_delete=models.CASCADE, related_name='submissions')
    data = models.JSONField()  # field_id -> value mapping
    status = models.CharField(
        choices=['pending','accepted','rejected'],
        default='pending'
    )
    rejection_reason = models.TextField(null=True, blank=True)
    reviewed_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='reviewed_submissions')
    reviewed_at = models.DateTimeField(null=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    synced_at = models.DateTimeField(null=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['tenant', 'form']),
            models.Index(fields=['tenant', 'agent']),
            models.Index(fields=['tenant', 'submitted_at']),
        ]
```

### Billing Models

```python
# billing/models.py
class Plan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    name = models.CharField(max_length=100)
    monthly_price = models.DecimalField(max_digits=10, decimal_places=2)
    features = models.ManyToManyField('PremiumFeature', through='PlanFeature')
    created_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

class PremiumFeature(models.Model):
    key = models.CharField(max_length=100, unique=True)  # e.g. 'ai_reports', 'advanced_analytics'
    name = models.CharField(max_length=100)
    is_premium = models.BooleanField(default=True)

class PlanFeature(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE)
    feature = models.ForeignKey(PremiumFeature, on_delete=models.CASCADE)

class BillingChangeLog(models.Model):
    super_admin = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    old_plan = models.ForeignKey(Plan, null=True, on_delete=models.SET_NULL, related_name='+')
    new_plan = models.ForeignKey(Plan, null=True, on_delete=models.SET_NULL, related_name='+')
    timestamp = models.DateTimeField(auto_now_add=True)
```

### Notification and Issue Models

```python
# notifications/models.py
class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE)
    recipient = models.ForeignKey(User, on_delete=models.CASCADE)
    channel = models.CharField(choices=['push','email'])
    event_type = models.CharField(max_length=100)
    payload = models.JSONField()
    status = models.CharField(choices=['pending','sent','failed'], default='pending')
    retry_count = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    last_attempted_at = models.DateTimeField(null=True)

class NotificationPreference(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    event_type = models.CharField(max_length=100)
    email_enabled = models.BooleanField(default=True)
    push_enabled = models.BooleanField(default=True)

# issues/models.py
class IssueReport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE)
    agent = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=150)
    description = models.TextField(max_length=2000)
    status = models.CharField(choices=['open','in_progress','resolved'], default='open')
    resolution_note = models.TextField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class IssueAttachment(models.Model):
    issue = models.ForeignKey(IssueReport, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='issue_attachments/')
    file_type = models.CharField(max_length=50)
    file_size = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)
```

### Impersonation and Export Models

```python
# superadmin/models.py
class ImpersonationSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    super_admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    token_jti = models.CharField(max_length=255, unique=True)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True)
    expires_at = models.DateTimeField()

# exports/models.py
class ExportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE)
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE)
    form = models.ForeignKey('forms.Form', null=True, on_delete=models.SET_NULL)
    date_from = models.DateField(null=True)
    date_to = models.DateField(null=True)
    file_format = models.CharField(choices=['csv','xlsx'])
    status = models.CharField(choices=['queued','processing','complete','failed'], default='queued')
    file_url = models.URLField(null=True)
    expires_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True)
```

### Flutter / Mobile Local Schema (Drift)

```dart
// Drift table definitions (SQLite)
class LocalSubmissions extends Table {
  TextColumn get id => text()();           // client UUID
  TextColumn get formId => text()();
  TextColumn get formTitle => text()();
  TextColumn get data => text()();         // JSON string
  TextColumn get status => text()();       // pending_sync | synced | sync_failed
  TextColumn get verificationStatus => text()(); // pending | accepted | rejected
  TextColumn get rejectionReason => text().nullable()();
  DateTimeColumn get createdAt => dateTime()();
  DateTimeColumn get syncedAt => dateTime().nullable()();
}

class LocalIssueReports extends Table {
  TextColumn get id => text()();
  TextColumn get title => text()();
  TextColumn get description => text()();
  TextColumn get status => text()();       // open | in_progress | resolved
  TextColumn get syncStatus => text()();   // pending_sync | synced | sync_failed
  TextColumn get resolutionNote => text().nullable()();
  DateTimeColumn get createdAt => dateTime()();
}

class SyncQueue extends Table {
  IntColumn get id => integer().autoIncrement()();
  TextColumn get recordType => text()();   // submission | issue_report
  TextColumn get recordId => text()();
  IntColumn get retryCount => integer().withDefault(const Constant(0))();
  DateTimeColumn get nextRetryAt => dateTime()();
  TextColumn get lastError => text().nullable()();
}
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*


### Property 1: Tenant Isolation

*For any* two distinct tenants A and B, and any resource (form, submission, agent, issue report, analytics data) belonging to tenant A, an API request authenticated as a user of tenant B SHALL receive an HTTP 403 Forbidden response and no data from tenant A's namespace.

**Validates: Requirements 1.8, 22.1**

---

### Property 2: Organization Registration Round-Trip

*For any* valid registration payload (unique slug, valid email, password ≥ 8 characters, non-empty org name), submitting the registration endpoint SHALL result in exactly one Organization record and exactly one linked owner User record persisted in the database, with the User's `tenant_id` matching the Organization's `id`.

**Validates: Requirements 1.2**

---

### Property 3: Slug Uniqueness Enforcement

*For any* slug that is already registered to an existing Organization, a subsequent registration attempt using that same slug SHALL return an HTTP 400 response containing a field-level validation error that identifies the `slug` field by name.

**Validates: Requirements 1.3, 1.5**

---

### Property 4: JWT Token Scope and Expiry

*For any* valid Org Admin credentials, the issued JWT access token SHALL contain a `tenant_id` claim matching the user's organization, an `exp` claim set to exactly 15 minutes from issuance, and the refresh token SHALL have an `exp` claim set to exactly 30 days from issuance.

**Validates: Requirements 2.2**

---

### Property 5: Form Persistence and Tenant Binding

*For any* valid form definition submitted by an authenticated Org Admin, saving the form SHALL result in a persisted Form record with a unique UUID, a `tenant_id` matching the submitting admin's tenant, and a `field_schema` that is structurally identical to the submitted definition.

**Validates: Requirements 3.2**

---

### Property 6: Form Duplication Invariant

*For any* existing Form with title T and field schema S, duplicating the form SHALL produce a new Form record in draft status with title "Copy of T" and a `field_schema` that is structurally identical to S, while leaving the original Form unchanged.

**Validates: Requirements 3.8**

---

### Property 7: Submission Acceptance State Transition

*For any* Submission in `pending` status, accepting it SHALL transition its status to `accepted`, set `reviewed_by` to the accepting admin's ID, and set `reviewed_at` to a timestamp within 1 second of the acceptance request. The accepted submission SHALL appear in the tenant's analytics accepted count.

**Validates: Requirements 4.2, 4.7**

---

### Property 8: Submission Rejection State Transition

*For any* Submission in `pending` status and any rejection reason string of 1–500 non-blank characters, rejecting it SHALL transition its status to `rejected`, persist the rejection reason, set `reviewed_by`, and enqueue exactly one push notification to the submitting agent. The rejected submission SHALL NOT appear in the tenant's accepted analytics count.

**Validates: Requirements 4.4, 4.8**

---

### Property 9: Submission Resubmission Resets to Pending

*For any* Submission in `rejected` status, resubmitting it (whether online or after offline sync) SHALL reset its status to `pending` and SHALL NOT allow the status to be set to any value other than `pending` on resubmission.

**Validates: Requirements 14.8**

---

### Property 10: Server-Side Submission Deduplication

*For any* client-generated Submission UUID, submitting that UUID to the sync endpoint N times (N ≥ 1) SHALL result in exactly one Submission record in the database. All subsequent submissions with the same UUID SHALL be acknowledged as successful without creating duplicate records.

**Validates: Requirements 21.8**

---

### Property 11: Exponential Backoff Interval Correctness

*For any* retry attempt number n ≥ 0, the computed sync retry interval SHALL equal `min(30 × 2^n, 600)` seconds. The interval SHALL never exceed 600 seconds (10 minutes) regardless of how large n becomes.

**Validates: Requirements 21.3**

---

### Property 12: Password Storage Security

*For any* plaintext password string P, the value stored in the database SHALL NOT equal P, and the Argon2 verification function `verify(P, stored_hash)` SHALL return True. The stored hash for two identical passwords SHALL differ due to per-user salting.

**Validates: Requirements 22.3**

---

### Property 13: Refresh Token Invalidation After Logout

*For any* active refresh token T belonging to a user, after that user logs out or their account is suspended, presenting T to the token refresh endpoint SHALL return an HTTP 401 Unauthorized response. The token SHALL be present in the blacklist table within 1 second of the logout/suspension event.

**Validates: Requirements 22.4**

---

### Property 14: AI Report Prompt Completeness

*For any* non-empty set of Accepted Submissions for a given form and date range, the structured prompt sent to the Grok AI API SHALL contain all field values from every included submission, and SHALL contain only Accepted Submissions (no Pending or Rejected submissions).

**Validates: Requirements 8.2, 8.7**

---

### Property 15: Export Data Completeness

*For any* set of Submissions matching a given form and date range filter, the generated CSV or Excel export file SHALL contain exactly one data row per Submission, with each row containing all field values in the correct column mapping defined by the form's field schema.

**Validates: Requirements 9.1**

---

### Property 16: Import Atomicity on Validation Failure

*For any* import file containing at least one row with a missing required field, type mismatch, or malformed value, the import operation SHALL create zero Submission records in the database and SHALL return an error summary listing every invalid row number, field name, and error description.

**Validates: Requirements 9.5**

---

### Property 17: Notification Retry Bound

*For any* notification that fails delivery on the first attempt, the platform SHALL retry delivery at most 3 times. After 3 failed attempts, the notification SHALL be marked as `permanently_failed` and no further delivery attempts SHALL be made.

**Validates: Requirements 23.3**

---

## Error Handling

### API Error Response Format

All API errors follow a consistent JSON structure:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields failed validation.",
    "fields": {
      "slug": ["This slug is already taken."],
      "email": ["Enter a valid email address."]
    }
  }
}
```

### Error Categories and HTTP Status Codes

| Scenario | HTTP Status | Error Code |
|---|---|---|
| Field validation failure | 400 | VALIDATION_ERROR |
| Authentication failure | 401 | AUTHENTICATION_FAILED |
| Invalid/expired/blacklisted JWT | 401 | TOKEN_INVALID |
| Insufficient permissions (RBAC) | 403 | PERMISSION_DENIED |
| Cross-tenant access attempt | 403 | TENANT_ISOLATION_VIOLATION |
| Resource not found | 404 | NOT_FOUND |
| Rate limit exceeded | 429 | RATE_LIMIT_EXCEEDED |
| Grok AI timeout (30s) | 504 | AI_SERVICE_TIMEOUT |
| Internal server error | 500 | INTERNAL_ERROR |

### Submission Verification Error Handling

```mermaid
stateDiagram-v2
    [*] --> Pending : Agent submits
    Pending --> Accepted : Admin accepts
    Pending --> Rejected : Admin rejects (reason required)
    Rejected --> Pending : Agent resubmits
    Accepted --> [*] : Read-only
```

- Transitions not shown in the diagram are rejected with HTTP 400 `INVALID_STATUS_TRANSITION`
- Rejection without a reason (1–500 non-blank chars) returns HTTP 400 `VALIDATION_ERROR`

### Issue Report Status Transitions

Allowed transitions: `open → in_progress`, `open → resolved`, `in_progress → resolved`

Invalid transitions return HTTP 400 with `INVALID_STATUS_TRANSITION`.

### Offline Sync Error Handling (Flutter)

```
SyncQueue entry created
    ↓
Attempt sync
    ↓ success → mark Synced, remove from queue
    ↓ failure → increment retry_count
                 if retry_count < max_retries:
                     set next_retry_at = now + min(30 * 2^retry_count, 600)s
                 else:
                     mark Sync Failed, display indicator
```

### Celery Task Error Handling

All Celery tasks use `autoretry_for=(Exception,)` with `max_retries=3` and `countdown=60`. On final failure:
- Export jobs: status set to `failed`, no email sent
- AI report jobs: status set to `failed`, user sees error in dashboard
- Notification jobs: retry count incremented; after 3 failures, marked `permanently_failed`
- Push notification failures never block the underlying business operation (rejection, status update)

### Grok AI Error Handling

```python
# reports/tasks.py
@shared_task(bind=True, max_retries=3)
def generate_ai_report(self, report_id):
    try:
        response = grok_client.complete(prompt, timeout=30)
        if response.is_partial:
            report.status = 'partial'
        else:
            report.status = 'complete'
        report.content = response.text
    except GrokTimeoutError:
        report.status = 'failed'
        report.error = 'AI service timed out after 30 seconds'
    except GrokAPIError as e:
        report.status = 'failed'
        report.error = str(e)
    report.save()
```

---

## Testing Strategy

### Dual Testing Approach

The testing strategy combines unit/example-based tests for specific behaviors with property-based tests for universal correctness guarantees.

**Property-Based Testing Library**: `hypothesis` (Python) for backend; `fast_check` (Dart) for Flutter mobile.

Each property test runs a minimum of **100 iterations** with randomized inputs.

### Backend Testing (Django / DRF)

**Unit and Example Tests** (`pytest-django`):
- Authentication flows (login, token refresh, logout, account lockout)
- Form CRUD operations and field validation
- Submission status transitions (accept, reject, resubmit)
- RBAC permission enforcement per role
- Billing plan assignment and feature flag enforcement
- Impersonation token issuance and scope restriction
- Issue report status transition validation
- Export/import file format validation

**Property-Based Tests** (`hypothesis`):

```python
# Tag format: Feature: dct-data-collection-platform, Property N: <property_text>

# Property 1: Tenant Isolation
@given(tenant_a=tenant_strategy(), tenant_b=tenant_strategy(), resource=resource_strategy())
@settings(max_examples=100)
def test_tenant_isolation(tenant_a, tenant_b, resource):
    # Feature: dct-data-collection-platform, Property 1: Tenant isolation
    ...

# Property 10: Submission Deduplication
@given(submission=submission_strategy(), n=st.integers(min_value=2, max_value=10))
@settings(max_examples=100)
def test_submission_deduplication(submission, n):
    # Feature: dct-data-collection-platform, Property 10: Server-side deduplication
    ...

# Property 11: Exponential Backoff
@given(n=st.integers(min_value=0, max_value=20))
@settings(max_examples=100)
def test_exponential_backoff_interval(n):
    # Feature: dct-data-collection-platform, Property 11: Exponential backoff interval
    expected = min(30 * (2 ** n), 600)
    assert compute_backoff_interval(n) == expected
```

**Integration Tests**:
- WebSocket analytics push on submission sync (5-second SLA)
- Rate limiting enforcement (100 req/min per user, 20 req/min unauthenticated)
- Celery task execution (export generation, AI report, notification delivery)
- FCM push notification delivery with retry logic
- Email delivery via SendGrid

**Smoke Tests**:
- JWT token issuance and blacklisting via `djangorestframework-simplejwt`
- Argon2 password hashing configuration
- Redis channel layer connectivity
- Celery broker connectivity

### Flutter Mobile Testing (`flutter_test` + `fast_check`)

**Unit Tests**:
- Drift database CRUD operations
- Sync queue management
- JWT storage and retrieval from encrypted storage
- Form field validation logic
- Offline/online state detection

**Property-Based Tests** (`fast_check` Dart):

```dart
// Property 11: Exponential backoff
test('backoff interval never exceeds 600s', () {
  // Feature: dct-data-collection-platform, Property 11: Exponential backoff
  fc.assert(fc.property(fc.integer(min: 0, max: 30), (n) {
    final interval = SyncQueue.computeBackoff(n);
    expect(interval, lessThanOrEqualTo(600));
    expect(interval, equals(min(30 * pow(2, n), 600)));
  }), numRuns: 100);
});

// Property 10: Local deduplication
test('sync queue does not enqueue duplicate submission IDs', () {
  // Feature: dct-data-collection-platform, Property 10: Deduplication
  fc.assert(fc.property(fc.uuid(), (id) async {
    await syncQueue.enqueue(id, 'submission');
    await syncQueue.enqueue(id, 'submission');
    final count = await syncQueue.countById(id);
    expect(count, equals(1));
  }), numRuns: 100);
});
```

**Widget Tests**:
- Form field rendering and sequential navigation
- Submission status indicator colors (green/red/yellow)
- Offline sync status indicators
- In-app notification banner display

**Integration Tests**:
- Full offline → sync → status update flow
- Token refresh on expiry
- FCM token registration and push receipt

### Test Coverage Targets

| Layer | Target Coverage |
|---|---|
| Backend unit + property tests | ≥ 85% line coverage |
| API endpoint integration tests | 100% of documented endpoints |
| Flutter unit + property tests | ≥ 80% line coverage |
| Flutter widget tests | All screens with user interaction |

### CI/CD Pipeline

```yaml
# GitHub Actions / equivalent
stages:
  - lint: ruff, black, mypy (backend); dart analyze, flutter analyze (mobile)
  - test:
      backend: pytest --hypothesis-seed=0 --cov=apps --cov-report=xml
      mobile: flutter test --coverage
  - integration: docker-compose up + pytest integration/
  - security: bandit (Python), dependency audit
```

---

## Implementation Reference

This section captures the concrete implementation patterns — ViewSets, serializers, and mobile client notes — that bridge the design to working code.

### 1. ViewSets

All ViewSets follow the same pattern: `get_queryset` filters by `request.user.organization` to enforce tenant isolation automatically.

#### Auth Views

```python
class LoginView(generics.GenericAPIView):
    """Single login endpoint for all user types.
    Returns JWT tokens + user_type so the client routes correctly."""
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        refresh["user_type"] = user.user_type
        refresh["org_slug"]  = user.organization.slug if user.organization else None
        return Response({
            "access":    str(refresh.access_token),
            "refresh":   str(refresh),
            "user_type": user.user_type,
            "org_slug":  user.organization.slug if user.organization else None,
            "user": {
                "id":        str(user.id),
                "email":     user.email,
                "full_name": user.full_name,
                "avatar":    request.build_absolute_uri(user.avatar.url) if user.avatar else None,
            }
        })

class LogoutView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            token = RefreshToken(request.data.get("refresh"))
            token.blacklist()
        except Exception:
            pass
        return Response({"detail": "Logged out."})
```

#### Super Admin — Organization Impersonation (corrected)

```python
@action(detail=True, methods=["post"])
def impersonate(self, request, pk=None):
    """Issues a scoped impersonation JWT. Logs session to ImpersonationSession."""
    from datetime import timedelta
    org = self.get_object()
    if org.status != "active":
        return Response({"detail": "Cannot impersonate a suspended org."}, status=400)
    admin = org.users.filter(user_type="org_admin", is_active=True).first()
    if not admin:
        return Response({"detail": "No active admin found."}, status=404)
    refresh = RefreshToken.for_user(admin)
    refresh["impersonation"] = True
    refresh["impersonating_super_admin_id"] = str(request.user.id)
    ImpersonationSession.objects.create(
        super_admin=request.user,
        organization=org,
        token_jti=str(refresh.access_token["jti"]),
        expires_at=timezone.now() + timedelta(hours=2),
    )
    return Response({
        "access":  str(refresh.access_token),
        "refresh": str(refresh),
    })
```

#### Org Admin — Form Management

```python
class FormTemplateViewSet(viewsets.ModelViewSet):
    serializer_class   = FormTemplateSerializer
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("forms")]

    def get_queryset(self):
        return FormTemplate.objects.filter(
            organization=self.request.user.organization
        ).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        form = self.get_object()
        if not form.schema.get("fields"):
            return Response({"detail": "Cannot publish a form with no fields."}, status=400)
        form.status = "published"
        form.save()
        return Response({"detail": "Form published."})

    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        form = self.get_object()
        form.pk = None
        form.title  = f"Copy of {form.title}"
        form.status = "draft"
        form.save()
        return Response(FormTemplateSerializer(form).data, status=201)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Assign form to specific agents. If no assignments exist, form is visible to all."""
        form      = self.get_object()
        agent_ids = request.data.get("agent_ids", [])
        due_date  = request.data.get("due_date")
        created   = []
        for agent_id in agent_ids:
            agent = get_object_or_404(
                User, id=agent_id, user_type="agent",
                organization=request.user.organization
            )
            FormAssignment.objects.get_or_create(
                form=form, agent=agent,
                defaults={"assigned_by": request.user, "due_date": due_date}
            )
            created.append(str(agent.id))
        return Response({"assigned_to": created})
```

#### Org Admin — Submission Review

```python
class AdminSubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class   = FormSubmissionSerializer
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("submissions")]

    def get_queryset(self):
        qs = FormSubmission.objects.filter(
            organization=self.request.user.organization
        ).select_related("agent", "form").prefetch_related("reviews", "attachments")
        p = self.request.query_params
        if p.get("status") and p["status"] != "all":
            qs = qs.filter(status=p["status"])
        if p.get("form_id"):   qs = qs.filter(form_id=p["form_id"])
        if p.get("agent_id"):  qs = qs.filter(agent_id=p["agent_id"])
        if p.get("date_from"): qs = qs.filter(submitted_at__date__gte=p["date_from"])
        if p.get("date_to"):   qs = qs.filter(submitted_at__date__lte=p["date_to"])
        return qs.order_by("-submitted_at")

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        submission = self.get_object()
        # "synced" = arrived on server, pending review
        if submission.status != "synced":
            return Response({"detail": "Only synced submissions can be reviewed."}, status=400)
        serializer = SubmissionReviewActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action_val = serializer.validated_data["action"]
        comment    = serializer.validated_data.get("comment", "")
        # Reject requires a non-blank reason
        if action_val == "rejected" and not comment.strip():
            return Response({"detail": "Rejection reason is required."}, status=400)
        SubmissionReview.objects.create(
            submission=submission,
            reviewed_by=request.user,
            action=action_val,
            comment=comment,
            flagged_fields=serializer.validated_data.get("flagged_fields", []),
        )
        submission.status = action_val
        submission.save()
        # Notify agent
        Notification.objects.create(
            recipient=submission.agent,
            type=f"submission_{action_val}",
            title=f"Submission {action_val.capitalize()}",
            message=comment,
            related_submission=submission,
        )
        # Trigger FCM push async
        from common.tasks import send_push_notification
        send_push_notification.delay(
            user_id=str(submission.agent_id),
            title=f"Submission {action_val.capitalize()}",
            message=comment or f"Your submission for {submission.form.title} was {action_val}.",
        )
        return Response({"detail": f"Submission {action_val}."})
```

#### Mobile Agent — Bulk Sync

```python
class AgentSubmissionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAgent]

    def get_queryset(self):
        return FormSubmission.objects.filter(
            agent=self.request.user
        ).prefetch_related("reviews", "attachments").order_by("-submitted_at")

    def partial_update(self, request, pk=None):
        """Agent can only edit rejected submissions — resets to synced for re-review."""
        submission = self.get_object()
        if submission.status != "rejected":
            return Response({"detail": "Only rejected submissions can be edited."}, status=400)
        submission.data     = request.data.get("data", submission.data)
        submission.status   = "synced"
        submission.synced_at = timezone.now()
        submission.save()
        return Response(FormSubmissionSerializer(submission).data)

    @action(detail=False, methods=["post"])
    def sync(self, request):
        """Bulk offline sync. Deduplicates using client-generated local_id."""
        serializer = SubmissionBulkSyncSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created, skipped = [], []
        for item in serializer.validated_data["submissions"]:
            local_id = item.get("local_id", "")
            if local_id and FormSubmission.objects.filter(
                agent=request.user, local_id=local_id
            ).exists():
                skipped.append(local_id)
                continue
            sub = FormSubmission.objects.create(
                agent=request.user,
                organization=request.user.organization,
                form=item["form"],
                data=item["data"],
                local_id=local_id,
                latitude=item.get("latitude"),
                longitude=item.get("longitude"),
                submitted_at=item.get("submitted_at", timezone.now()),
                synced_at=timezone.now(),
                status="synced",
            )
            created.append(str(sub.id))
            # Trigger live analytics push
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                f"analytics_{request.user.organization_id}",
                {"type": "analytics.update", "data": {"new_submission": str(sub.id)}}
            )
        return Response({"synced": len(created), "skipped": len(skipped), "ids": created})
```

#### Agent Form Discovery

```python
class AgentFormViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Form assignment logic:
    - If FormAssignment records exist for a form → show only to assigned agents
    - If no FormAssignment records exist for a published form → show to ALL agents in tenant
    """
    serializer_class   = FormTemplateSerializer
    permission_classes = [IsAgent]

    def get_queryset(self):
        user = self.request.user
        org  = user.organization
        # Forms explicitly assigned to this agent
        assigned_ids = FormAssignment.objects.filter(
            agent=user
        ).values_list("form_id", flat=True)
        # Published forms with NO assignments (available to all agents)
        unassigned_published = FormTemplate.objects.filter(
            organization=org, status="published"
        ).exclude(assignments__isnull=False).values_list("id", flat=True)
        return FormTemplate.objects.filter(
            id__in=list(assigned_ids) + list(unassigned_published),
            status="published",
        )
```

---

### 2. Key Serializers

```python
class LoginSerializer(serializers.Serializer):
    """Single login for all user types. org_slug required for non-super-admins."""
    email    = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    org_slug = serializers.SlugField(required=False, allow_blank=True)

    def validate(self, data):
        user = authenticate(email=data["email"], password=data["password"])
        if not user:
            raise serializers.ValidationError("Invalid credentials.")
        if not user.is_active:
            raise serializers.ValidationError("Account is disabled.")
        if user.user_type in ("org_admin", "org_user", "agent"):
            if not data.get("org_slug"):
                raise serializers.ValidationError("Organization slug is required.")
            if not user.organization or user.organization.slug != data["org_slug"]:
                raise serializers.ValidationError("Organization not found.")
            if user.organization.status != "active":
                raise serializers.ValidationError("Organization account is suspended.")
        data["user"] = user
        return data

class UserCreateSerializer(serializers.ModelSerializer):
    """Creates org_user or agent. Handles role assignment and AgentProfile creation."""
    password = serializers.CharField(write_only=True, min_length=8)
    role_id  = serializers.UUIDField(write_only=True, required=False)

    class Meta:
        model  = User
        fields = ["email", "username", "password", "first_name", "last_name",
                  "phone", "user_type", "role_id"]

    def create(self, validated_data):
        role_id  = validated_data.pop("role_id", None)
        password = validated_data.pop("password")
        org      = self.context["organization"]
        user     = User.objects.create_user(password=password, organization=org, **validated_data)
        if role_id:
            role = AdminRole.objects.get(id=role_id, organization=org)
            UserRole.objects.create(user=user, role=role)
        if user.user_type == "agent":
            AgentProfile.objects.create(user=user)
        return user

class OrganizationCreateSerializer(serializers.ModelSerializer):
    """Super admin creates org + first admin user atomically."""
    admin_email      = serializers.EmailField(write_only=True)
    admin_password   = serializers.CharField(write_only=True, min_length=8)
    admin_first_name = serializers.CharField(write_only=True)
    admin_last_name  = serializers.CharField(write_only=True)

    class Meta:
        model  = Organization
        fields = ["name", "slug", "email", "phone", "address", "website", "country",
                  "admin_email", "admin_password", "admin_first_name", "admin_last_name"]

    def create(self, validated_data):
        admin_data = {
            "email":      validated_data.pop("admin_email"),
            "password":   validated_data.pop("admin_password"),
            "first_name": validated_data.pop("admin_first_name"),
            "last_name":  validated_data.pop("admin_last_name"),
        }
        org = Organization.objects.create(**validated_data)
        User.objects.create_user(
            email=admin_data["email"],
            username=admin_data["email"],
            password=admin_data["password"],
            first_name=admin_data["first_name"],
            last_name=admin_data["last_name"],
            user_type="org_admin",
            organization=org,
        )
        return org

class SubmissionBulkSyncSerializer(serializers.Serializer):
    submissions = SubmissionSyncSerializer(many=True)

class SubmissionSyncSerializer(serializers.ModelSerializer):
    class Meta:
        model  = FormSubmission
        fields = ["local_id", "form", "data", "latitude", "longitude", "submitted_at"]

class SubmissionReviewActionSerializer(serializers.Serializer):
    action         = serializers.ChoiceField(choices=["accepted", "rejected"])
    comment        = serializers.CharField(required=False, allow_blank=True)
    flagged_fields = serializers.ListField(child=serializers.CharField(),
                                           required=False, default=list)

class GenerateReportSerializer(serializers.Serializer):
    title         = serializers.CharField()
    report_type   = serializers.ChoiceField(choices=["summary", "analytics", "custom"])
    filters       = serializers.DictField(required=False, default=dict)
    custom_prompt = serializers.CharField(required=False, allow_blank=True)

class DataExportRequestSerializer(serializers.Serializer):
    form_id   = serializers.UUIDField(required=False)
    format    = serializers.ChoiceField(choices=["csv", "xlsx", "json"])
    date_from = serializers.DateField(required=False)
    date_to   = serializers.DateField(required=False)
    status    = serializers.ChoiceField(
        choices=["draft", "synced", "accepted", "rejected", "all"],
        required=False, default="all"
    )
    agent_ids = serializers.ListField(child=serializers.UUIDField(),
                                      required=False, default=list)
```

---

### 3. API Response Codes

| Code | Meaning | When used |
|---|---|---|
| 200 | OK | Successful GET, PATCH |
| 201 | Created | Successful POST (resource created) |
| 202 | Accepted | Async job queued (export, AI report) |
| 204 | No Content | Successful DELETE |
| 400 | Bad Request | Validation error, invalid state transition |
| 401 | Unauthorized | Missing, expired, or blacklisted JWT |
| 403 | Forbidden | Valid token but wrong role/permission/tenant |
| 404 | Not Found | Resource does not exist |
| 429 | Too Many Requests | Rate limit exceeded |
| 500 | Server Error | Unhandled exception |

---

### 4. Flutter Mobile — Implementation Notes

```
1. LOGIN FLOW
   POST /api/auth/login/ with { email, password, org_slug }
   Store access + refresh tokens in flutter_secure_storage
   user_type in response drives dashboard routing:
     super_admin → Super Admin dashboard
     org_admin   → Full admin dashboard
     org_user    → Role-restricted dashboard
     agent       → Mobile app dashboard

2. OFFLINE FORM COLLECTION
   Download form schema: GET /api/agent/forms/{id}/
   Store schema in SQLite (Drift) for offline use
   Save each filled record to SQLite with local_id = UUID.v4() generated on device
   When internet available → POST /api/agent/submissions/sync/
   Body: { submissions: [{ local_id, form, data{}, latitude?, longitude?, submitted_at }] }
   Returns: { synced: N, skipped: N, ids: [] }

3. FORM ASSIGNMENT LOGIC
   GET /api/agent/forms/ returns:
     - Forms explicitly assigned to this agent via FormAssignment
     - Published forms with NO assignments (visible to all agents in tenant)
   No client-side filtering needed — server handles this.

4. SUBMISSION STATUS COLORS (UI)
   draft    (local only, not synced) → Yellow  (pending collection)
   synced   (on server, awaiting review) → Blue
   accepted → Green  (read-only, not editable)
   rejected → Red    (Edit button shown, rejection reason displayed)

5. TOKEN REFRESH
   Intercept 401 in Dio interceptor
   POST /api/auth/token/refresh/ with stored refresh token
   Retry original request with new access token
   If refresh fails → clear storage, redirect to login

6. PUSH NOTIFICATIONS (FCM)
   On login, register FCM token:
     PATCH /api/profile/ with { device_token: "<fcm_token>" }
   Handle incoming FCM messages in background and foreground
   Show in-app banner when app is open

7. SYNC QUEUE (Drift SyncQueue table)
   On submit: write to LocalSubmissions + add to SyncQueue
   Background isolate monitors connectivity
   On connection: process SyncQueue in order
   Backoff: min(30 * 2^retryCount, 600) seconds between retries
   After max retries: mark as sync_failed, show indicator

8. WEBSOCKET (Admin Dashboard — Next.js)
   Connect: ws://api.yourdomain.com/ws/admin/analytics/
   Reconnect on disconnect with exponential backoff
   On "new_submission" event: update counters without page reload
   Connect: ws://api.yourdomain.com/ws/notifications/{user_id}/
   On "notification" event: show toast + increment badge count
```
