# Implementation Plan: DCT Data Collection Platform

## Overview

This plan converts the DCT design into incremental coding tasks. Each task builds on the previous, ending with all components wired together. The backend is Django + DRF + Celery + Django Channels; the web dashboard is Next.js; the mobile app is Flutter with Drift/SQLite.

## Tasks

- [x] 1. Project scaffolding and configuration
  - Create the `dct_backend/` Django project with `config/settings/base.py`, `development.py`, and `production.py`
  - Configure PostgreSQL (`dj-database-url`), Redis (`django-redis`), and Celery (`celery.py`) in base settings
  - Add `INSTALLED_APPS` for all 12 apps: `core`, `tenants`, `accounts`, `forms`, `submissions`, `analytics`, `reports`, `exports`, `notifications`, `billing`, `audit`, `superadmin`
  - Configure `CHANNEL_LAYERS` with Redis backend for Django Channels
  - Configure `CELERY_BEAT_SCHEDULE` with the three periodic tasks (`archive_expired_submissions`, `cleanup_expired_exports`, `refresh_analytics_cache`)
  - Set `PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]`
  - Configure `djangorestframework-simplejwt` with 15-minute access token and 30-day refresh token, token blacklisting enabled
  - Create `config/asgi.py` with Channels routing for `/ws/` paths
  - Create `config/urls.py` and `config/api_urls.py` with the full router and standalone URL patterns from the design
  - Create `common/middleware.py` stub, `common/permissions.py` stub, `common/pagination.py`, `common/validators.py`
  - _Requirements: 22.2, 22.3, 22.4, 22.5_

- [ ] 2. Core data models — tenants, accounts, roles
  - [x] 2.1 Implement `tenants/models.py`: `Organization` with UUID PK, slug, status choices, logo, billing FK, `data_retention_days`
    - Add `__str__`, `Meta.indexes` on `slug` and `status`
    - _Requirements: 1.1, 1.5, 11.1_
  - [x] 2.2 Implement `accounts/models.py`: custom `User` (AbstractBaseUser) with `user_type` choices (`super_admin`, `sub_super_admin`, `org_admin`, `agent`), `tenant` FK, `fcm_token`, `is_email_verified`; `Role`, `UserRole`, `RoleChangeAuditLog`
    - Add `AgentProfile` with `device_token` field
    - Configure `AUTH_USER_MODEL`
    - _Requirements: 2.10, 5.1, 6.1, 18.1_
  - [x] 2.3 Implement `billing/models.py`: `Plan`, `PremiumFeature`, `PlanFeature`, `BillingChangeLog`
    - _Requirements: 17.1, 17.5_
  - [x] 2.4 Implement `core/models.py`: `SystemSettings` singleton model
    - _Requirements: 16.6_
  - [x] 2.5 Implement `superadmin/models.py`: `ImpersonationSession` with `token_jti`, `expires_at`, `ended_at`
    - _Requirements: 19.2, 19.5_
  - [x] 2.6 Generate and run all migrations; verify schema in PostgreSQL
    - _Requirements: 1.2_

- [x] 3. Core data models — forms, submissions, notifications, exports, audit
  - [x] 3.1 Implement `forms/models.py`: `Form` with `field_schema` JSONField, status choices (`draft`, `published`, `unpublished`), `submission_count`; `FormAssignment` with `agent` FK and `due_date`
    - _Requirements: 3.1, 3.2, 3.3_
  - [x] 3.2 Implement `submissions/models.py`: `Submission` with client-generated UUID PK, `local_id` for deduplication, `data` JSONField, status choices (`pending`, `accepted`, `rejected`), `is_archived`, composite indexes on `(tenant, status)`, `(tenant, form)`, `(tenant, agent)`, `(tenant, submitted_at)`
    - _Requirements: 4.1, 14.8, 21.8_
  - [x] 3.3 Implement `notifications/models.py`: `Notification` with channel choices, `retry_count`, `last_attempted_at`, `status`; `NotificationPreference`
    - _Requirements: 23.1, 23.3, 23.4_
  - [x] 3.4 Implement `exports/models.py`: `ExportJob` with format choices, `file_url`, `expires_at`; `ImportJob` with `error_summary` JSONField
    - _Requirements: 9.1, 9.2, 9.3_
  - [x] 3.5 Implement `reports/models.py`: `AgentReport` (issue report) with `IssueAttachment`; `AdminReport` with `report_type`, `prompt_used`, `is_generated`, `generated_at`
    - _Requirements: 8.1, 10.1, 15.1_
  - [x] 3.6 Implement `audit/models.py`: `AuditLog` generic event log; `RoleChangeAuditLog` already in accounts — wire FK references
    - _Requirements: 6.8_
  - [x] 3.7 Generate and run migrations for all new apps; confirm all FK relationships resolve
    - _Requirements: 1.2_

- [x] 4. Tenant middleware and RBAC permission classes
  - [x] 4.1 Implement `TenantMiddleware` in `common/middleware.py`: decode JWT, resolve `Organization`, attach `request.tenant`, `request.user`, `request.is_impersonation`; return HTTP 403 on missing or mismatched tenant context
    - _Requirements: 1.8, 22.1_
  - [x] 4.2 Implement all permission classes in `common/permissions.py`: `IsSuperAdmin`, `IsOrgAdmin`, `IsOrgAdminOrUser`, `IsAgent`, and `HasRolePermission(section)` factory
    - _Requirements: 2.8, 6.6_
  - [x]* 4.3 Write property test for tenant isolation (Property 1)
    - **Property 1: Tenant Isolation** — for any two distinct tenants A and B, an API request authenticated as tenant B for a resource of tenant A SHALL return HTTP 403 and no data
    - **Validates: Requirements 1.8, 22.1**

- [x] 5. Authentication endpoints
  - [x] 5.1 Implement `RegisterOrganizationView`: validate slug uniqueness (3–63 chars, lowercase alphanumeric/hyphens), create `Organization` + owner `User` atomically, enqueue verification email
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7_
  - [x]* 5.2 Write property test for organization registration round-trip (Property 2)
    - **Property 2: Organization Registration Round-Trip** — for any valid payload, exactly one Organization and one linked owner User are created with matching tenant_id
    - **Validates: Requirements 1.2**
  - [x]* 5.3 Write property test for slug uniqueness enforcement (Property 3)
    - **Property 3: Slug Uniqueness Enforcement** — any duplicate slug returns HTTP 400 with a field-level error naming the `slug` field
    - **Validates: Requirements 1.3, 1.5**
  - [x] 5.4 Implement `LoginView` for all user types: validate credentials, issue JWT access (15 min) + refresh (30 days) with `tenant_id`, `user_type`, `org_slug` claims; return HTTP 401 on invalid credentials without revealing which field is wrong
    - _Requirements: 2.1, 2.2, 2.3_
  - [x]* 5.5 Write property test for JWT token scope and expiry (Property 4)
    - **Property 4: JWT Token Scope and Expiry** — issued access token contains `tenant_id` matching the user's org, `exp` = now + 15 min; refresh token `exp` = now + 30 days
    - **Validates: Requirements 2.2**
  - [x] 5.6 Implement `AgentLoginView`: accept `org_slug` + `username` + `password`; return same JWT structure; return HTTP 404 if org slug not found
    - _Requirements: 12.1, 12.8, 12.9_
  - [x] 5.7 Implement `LogoutView`: blacklist refresh token, return 200
    - _Requirements: 12.6, 22.4_
  - [x]* 5.8 Write property test for refresh token invalidation after logout (Property 13)
    - **Property 13: Refresh Token Invalidation After Logout** — after logout or suspension, presenting the refresh token returns HTTP 401; token appears in blacklist within 1 second
    - **Validates: Requirements 22.4_**
  - [x] 5.9 Implement `TokenRefreshView` (simplejwt built-in wired); implement `VerifyEmailView` with signed token link; implement `ChangePasswordView` with Argon2 re-hash
    - _Requirements: 2.4, 2.5, 1.4, 22.3_
  - [ ]* 5.10 Write property test for password storage security (Property 12)
    - **Property 12: Password Storage Security** — stored hash != plaintext; `verify(P, hash)` returns True; two identical passwords produce different hashes
    - **Validates: Requirements 22.3**
  - [x] 5.11 Implement account lockout: track failed login attempts in Redis; lock for 15 minutes after 5 consecutive failures; return remaining wait duration in error response
    - _Requirements: 2.9, 12.10_
  - [x] 5.12 Configure `django-ratelimit` or DRF throttling: 100 req/min per authenticated user, 20 req/min per unauthenticated IP
    - _Requirements: 22.5_

- [x] 6. Checkpoint — run all tests so far
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 7. Super Admin API
  - [x] 7.1 Implement `SuperAdminOrganizationViewSet`: list/create/retrieve/update organizations; `suspend` action (enqueue `invalidate_org_sessions`); `reactivate` action; `delete` action (require name confirmation, async data deletion)
    - _Requirements: 16.1, 16.2, 16.3, 16.4, 16.5_
  - [x] 7.2 Implement `ImpersonateOrgView` and `EndImpersonationView`: issue scoped impersonation JWT (2-hour expiry), create `ImpersonationSession` record, blacklist on end; prevent impersonation tokens from accessing super-admin endpoints
    - _Requirements: 19.1, 19.2, 19.4, 19.5, 19.6_
  - [x] 7.3 Implement `SuperAdminAnalyticsView`: aggregate total orgs, agents, submissions by status; cache in Redis, refresh every 60 seconds
    - _Requirements: 20.1, 16.6_
  - [ ] 7.4 Implement `SuperAdminUserViewSet` (sub-admin management): create/update/deactivate sub-super-admin accounts; send invitation email; enforce at least one permission remains
    - _Requirements: 18.1, 18.2, 18.5, 18.6_
  - [x] 7.5 Implement `BillingPlanViewSet` and `OrganizationSubscriptionViewSet`: CRUD plans with `PremiumFeature` M2M; assign plan to org with billing cycle dates; log changes to `BillingChangeLog`; enforce premium feature gating
    - _Requirements: 17.1, 17.2, 17.3, 17.5, 17.6_
  - [x] 7.6 Implement `SystemSettingsViewSet`: retrieve and patch singleton `SystemSettings`
    - _Requirements: 16.6_

- [x] 8. Org Admin — Form Management API
  - [x] 8.1 Implement `FormTemplateViewSet` with `get_queryset` filtered by `request.user.organization`; `perform_create` sets tenant and `created_by`; `publish` action validates non-empty `field_schema`; `unpublish` action; `duplicate` action (prefix "Copy of", reset to draft)
    - _Requirements: 3.2, 3.3, 3.4, 3.6, 3.7, 3.8, 3.9_
  - [x]* 8.2 Write property test for form persistence and tenant binding (Property 5)
    - **Property 5: Form Persistence and Tenant Binding** — saved form has unique UUID, `tenant_id` matches submitting admin's tenant, `field_schema` is structurally identical to submitted definition
    - **Validates: Requirements 3.2**
  - [ ]* 8.3 Write property test for form duplication invariant (Property 6)
    - **Property 6: Form Duplication Invariant** — duplicated form has title "Copy of T", identical `field_schema`, draft status; original form is unchanged
    - **Validates: Requirements 3.8**
  - [x] 8.4 Implement `assign` action on `FormTemplateViewSet`: create `FormAssignment` records for specified agent IDs with optional `due_date`
    - _Requirements: 3.3_

- [ ] 9. Org Admin — Submission Review API
  - [x] 9.1 Implement `AdminSubmissionViewSet` (read-only base) with filtering by `status`, `form_id`, `agent_id`, `date_from`, `date_to`; paginate at 50 per page
    - _Requirements: 4.1, 4.6_
  - [ ] 9.2 Implement `accept` action: transition `pending` → `accepted`, set `reviewed_by` and `reviewed_at`, trigger `refresh_analytics_cache` signal
    - _Requirements: 4.2, 4.7_
  - [x]* 9.3 Write property test for submission acceptance state transition (Property 7)
    - **Property 7: Submission Acceptance State Transition** — accepting a pending submission sets status=accepted, reviewed_by=admin ID, reviewed_at within 1 second; submission appears in accepted analytics count
    - **Validates: Requirements 4.2, 4.7**
  - [x] 9.4 Implement `reject` action: validate rejection reason (1–500 non-blank chars), transition `pending` → `rejected`, persist reason, enqueue `send_push_notification` to agent
    - _Requirements: 4.3, 4.4, 4.5, 4.8_
  - [x]* 9.5 Write property test for submission rejection state transition (Property 8)
    - **Property 8: Submission Rejection State Transition** — rejecting a pending submission with a valid reason sets status=rejected, persists reason, enqueues exactly one push notification; submission excluded from accepted analytics count
    - **Validates: Requirements 4.4, 4.8**

- [x] 10. Org Admin — Agent and User Management API
  - [x] 10.1 Implement `AgentViewSet`: create agent (validate unique username within tenant, 3–50 chars; full name 1–100 chars; password ≥ 8 chars); create `AgentProfile`; send credentials email; list with status filter
    - _Requirements: 5.1, 5.2, 5.3, 5.4_
  - [x] 10.2 Implement `suspend` and `reactivate` actions on `AgentViewSet`: mark account suspended/active; enqueue `invalidate_org_sessions` for the agent's user ID on suspend
    - _Requirements: 5.5, 5.6_
  - [x] 10.3 Implement `OrgUserViewSet`: create org_user with role assignment, send invitation email (48-hour link); update roles (apply immediately, write `RoleChangeAuditLog`); deactivate (revoke sessions, check `deactivate_admin` permission); prevent self-modification
    - _Requirements: 6.1, 6.2, 6.4, 6.5, 6.6, 6.7, 6.8_
  - [x] 10.4 Implement `AdminRoleViewSet`: CRUD custom roles with `permissions` JSONField; enforce built-in roles are read-only
    - _Requirements: 2.10, 2.11_

- [x] 11. Org Admin — Analytics API and WebSocket consumer
  - [x] 11.1 Implement `AdminAnalyticsView` (summary counters): read from Redis cache (`analytics_summary_{org_id}`); fall back to DB query if cache miss
    - _Requirements: 7.1, 7.6_
  - [x] 11.2 Implement per-form analytics endpoint (`/api/admin/analytics/per-form/`): submission counts and acceptance rate per form, tenant-scoped
    - _Requirements: 7.3_
  - [x] 11.3 Implement per-agent analytics endpoint (`/api/admin/analytics/per-agent/`): submission counts and last activity timestamp per agent
    - _Requirements: 7.4_
  - [x] 11.4 Implement time-series analytics endpoint (`/api/admin/analytics/time-series/`): filterable by form, agent, date range, status; granularity daily/weekly/monthly
    - _Requirements: 7.5_
  - [x] 11.5 Implement `AnalyticsConsumer` in `analytics/consumers.py`: `connect` joins `analytics_{tenant_id}` channel group; `analytics_update` handler sends JSON to client; configure Channels routing in `config/asgi.py`
    - _Requirements: 7.2_
  - [x] 11.6 Wire WebSocket push in `AgentSubmissionViewSet.sync`: after saving each new submission call `channel_layer.group_send` with updated counters; verify update reaches connected clients within 5 seconds
    - _Requirements: 7.2_

- [x] 12. Org Admin — AI Report Generation API
  - [x] 12.1 Implement `AdminReportViewSet`: `POST /api/admin/reports/` validates form + date range, checks for accepted submissions (return informational message if zero), creates `AdminReport` record, enqueues `generate_ai_report` Celery task, returns HTTP 202
    - _Requirements: 8.1, 8.2, 8.3_
  - [x] 12.2 Implement `generate_ai_report` Celery task: fetch accepted submissions, build structured prompt, call Grok AI API (30-second timeout), save content; handle partial/error/timeout responses; log request metadata (no full AI text)
    - _Requirements: 8.2, 8.4, 8.5, 8.6, 8.7, 8.8_
  - [x]* 12.3 Write property test for AI report prompt completeness (Property 14)
    - **Property 14: AI Report Prompt Completeness** — for any non-empty set of accepted submissions, the prompt contains all field values from every included submission and contains only accepted submissions
    - **Validates: Requirements 8.2, 8.7**

- [ ] 13. Org Admin — Data Export and Import API
  - [x] 13.1 Implement `DataExportViewSet`: `POST /api/admin/exports/` creates `ExportJob`, enqueues `process_data_export`, returns HTTP 202; `GET` lists jobs with status
    - _Requirements: 9.1, 9.2_
  - [ ] 13.2 Implement `process_data_export` Celery task: filter submissions, flatten with pandas, upload CSV/XLSX to S3/R2, generate 24-hour presigned URL, update `ExportJob`, email requester
    - _Requirements: 9.1, 9.2_
  - [x]* 13.3 Write property test for export data completeness (Property 15)
    - **Property 15: Export Data Completeness** — generated CSV/Excel contains exactly one row per matching submission with all field values in correct column mapping
    - **Validates: Requirements 9.1**
  - [x] 13.4 Implement `POST /api/admin/imports/` endpoint: parse CSV, validate all rows against form schema; on any error abort entire import and return error summary with row numbers, field names, and descriptions; on success create all `Submission` records with status=pending
    - _Requirements: 9.3, 9.4, 9.5_
  - [x]* 13.5 Write property test for import atomicity on validation failure (Property 16)
    - **Property 16: Import Atomicity on Validation Failure** — any import file with at least one invalid row creates zero Submission records and returns an error summary listing every invalid row
    - **Validates: Requirements 9.5**
  - [x] 13.6 Implement submission delete endpoint: require confirmation, remove from analytics within 60 seconds (invalidate cache), enforce tenant scope
    - _Requirements: 9.6, 9.7, 9.8_
  - [x] 13.7 Implement `cleanup_expired_exports` Celery task: delete S3/R2 objects for expired `ExportJob` records, mark status=expired
    - _Requirements: 9.2_

- [x] 14. Org Admin — Agent Issue Reports API
  - [x] 14.1 Implement `AdminAgentReportViewSet`: list with filters (status, agent name, date range); retrieve with attachments; `PATCH /status/` action enforcing allowed transitions (`open→in_progress`, `open→resolved`, `in_progress→resolved`); save resolution note; enqueue push notification to agent
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6_

- [ ] 15. Org Admin — Organization Profile and Settings API
  - [x] 15.1 Implement `ProfileView` (GET/PATCH): update org name, logo (JPEG/PNG/SVG ≤ 2 MB), contact email, slug (validate uniqueness, update agent login references, set 30-day redirect)
    - _Requirements: 11.1, 11.2, 11.3_
  - [x] 15.2 Implement notification preferences endpoint: CRUD `NotificationPreference` per user per event type
    - _Requirements: 11.4, 23.4_
  - [x] 15.3 Implement data retention policy endpoint: validate 1–3650 days, save to `Organization.data_retention_days`, immediately exclude submissions older than threshold from analytics cache
    - _Requirements: 11.5, 11.6_
  - [x] 15.4 Implement `archive_expired_submissions` Celery task: daily at 02:00, set `is_archived=True` for submissions older than `data_retention_days`
    - _Requirements: 11.7_

- [x] 16. Checkpoint — run all backend tests
  - Ensure all tests pass, ask the user if questions arise.

- [x] 17. Mobile Agent API
  - [x] 17.1 Implement `AgentFormViewSet`: form discovery logic — forms explicitly assigned to agent via `FormAssignment` UNION published forms with no assignments; return form schema for offline caching
    - _Requirements: 13.1, 13.3_
  - [x] 17.2 Implement `AgentSubmissionViewSet.sync` (bulk offline sync): deduplicate using `local_id` (skip if exists for this agent), create submissions with `status=synced`, trigger WebSocket analytics push per new submission
    - _Requirements: 13.8, 13.9, 21.2, 21.8_
  - [x]* 17.3 Write property test for server-side submission deduplication (Property 10)
    - **Property 10: Server-Side Submission Deduplication** — submitting the same `local_id` N times results in exactly one Submission record; all subsequent submissions are acknowledged without creating duplicates
    - **Validates: Requirements 21.8**
  - [x] 17.4 Implement `AgentSubmissionViewSet.partial_update`: allow edit only on `rejected` submissions, reset status to `synced` (pending re-review), update `synced_at`
    - _Requirements: 14.6, 14.7, 14.8_
  - [ ]* 17.5 Write property test for submission resubmission resets to pending (Property 9)
    - **Property 9: Submission Resubmission Resets to Pending** — resubmitting a rejected submission resets status to pending; no other status is allowed on resubmission
    - **Validates: Requirements 14.8**
  - [x] 17.6 Implement `AgentReportViewSet`: create issue report (title 1–150 chars, description 1–2000 chars, up to 5 attachments ≤ 10 MB each); list agent's own reports with status and resolution notes
    - _Requirements: 15.1, 15.2, 15.6_

- [x] 18. Notification system
  - [x] 18.1 Implement `send_push_notification` Celery task: look up `AgentProfile.device_token`, send FCM message via `firebase-admin` HTTP v1 API, update `Notification.status`; on failure increment `retry_count`; after 3 failures mark `permanently_failed`
    - _Requirements: 4.5, 23.1, 23.3_
  - [ ]* 18.2 Write property test for notification retry bound (Property 17)
    - **Property 17: Notification Retry Bound** — a notification that fails delivery is retried at most 3 times; after 3 failures it is marked permanently_failed with no further attempts
    - **Validates: Requirements 23.3**
  - [x] 18.3 Implement `send_email_notification` Celery task: render HTML template, send via SendGrid/SMTP `send_mail`; retry up to 3 times with 60-second delay
    - _Requirements: 23.2_
  - [x] 18.4 Implement `NotificationViewSet`: list unread notifications for authenticated user; `POST /{id}/read/` marks single notification read; `POST /read-all/` marks all read
    - _Requirements: 23.5_
  - [x] 18.5 Wire notification creation into all trigger points: submission accepted/rejected (agent push), new submission received (admin email), agent account created (admin email), export ready (admin email), issue report status updated (agent push)
    - _Requirements: 23.1, 23.2_

- [x] 19. Celery Beat periodic tasks and `refresh_analytics_cache`
  - [x] 19.1 Implement `refresh_analytics_cache` Celery task: every 60 seconds, aggregate submission counts by status per active org, write to Redis with 120-second TTL
    - _Requirements: 7.1, 16.6_
  - [x] 19.2 Implement `invalidate_org_sessions` Celery task: bulk-blacklist all outstanding simplejwt refresh tokens for all users of a given org
    - _Requirements: 5.5, 16.3_
  - [x] 19.3 Register all four periodic tasks in `CELERY_BEAT_SCHEDULE`: `archive_expired_submissions` (daily 02:00), `cleanup_expired_exports` (hourly), `refresh_analytics_cache` (every 60s); confirm Celery Beat starts without errors
    - _Requirements: 11.7, 9.2_

- [x] 20. Serializers and input validation
  - [x] 20.1 Implement `LoginSerializer`, `UserCreateSerializer`, `OrganizationCreateSerializer` as specified in the design; wire into their respective views
    - _Requirements: 1.6, 2.3, 5.1_
  - [x] 20.2 Implement `SubmissionBulkSyncSerializer`, `SubmissionSyncSerializer`, `SubmissionReviewActionSerializer`; enforce rejection reason length (1–500 non-blank chars)
    - _Requirements: 4.3, 13.8_
  - [x] 20.3 Implement `GenerateReportSerializer`, `DataExportRequestSerializer`; validate date range logic (date_from ≤ date_to)
    - _Requirements: 8.1, 9.1_
  - [x] 20.4 Implement server-side input sanitization in `common/validators.py`: reject SQL injection, XSS, and command injection patterns; return HTTP 400 and log attempt with user ID and IP
    - _Requirements: 22.6, 22.8_

- [ ] 21. Checkpoint — full backend integration tests
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 22. Next.js web dashboard — project setup and shared infrastructure
  - [ ] 22.1 Scaffold Next.js 14 app with TypeScript, Tailwind CSS, and App Router; configure `axios` instance with JWT interceptor (attach access token, refresh on 401, redirect to login on refresh failure)
    - _Requirements: 2.4, 2.5_
  - [ ] 22.2 Implement role-based routing middleware: read `user_type` and role permissions from JWT/session; redirect to access-denied page for unauthorized routes
    - _Requirements: 2.6, 2.7_
  - [ ] 22.3 Implement shared `useWebSocket` hook: connect to `wss://.../ws/admin/analytics/`, reconnect with exponential backoff on disconnect, expose latest message to consumers
    - _Requirements: 7.2_
  - [ ] 22.4 Implement shared `useNotifications` hook: connect to `wss://.../ws/notifications/{user_id}/`, show in-app toast banner on `notification` event, increment badge count
    - _Requirements: 23.5_

- [ ] 23. Next.js — Super Admin dashboard
  - [ ] 23.1 Implement Super Admin login page: email + password form, call `POST /api/auth/login/`, store tokens, route to Super Admin dashboard
    - _Requirements: 2.1, 2.2_
  - [ ] 23.2 Implement Organizations list page: table with name, slug, registration date, agent count, status; suspend/reactivate/delete actions (delete requires typing org name to confirm)
    - _Requirements: 16.1, 16.2, 16.3, 16.4, 16.5_
  - [ ] 23.3 Implement Impersonation flow: "Impersonate" button calls `POST /api/super-admin/organizations/{id}/impersonate/`, stores impersonation token, opens Org Admin dashboard with persistent non-dismissible banner; "End Impersonation" calls end endpoint
    - _Requirements: 19.1, 19.2, 19.3, 19.4_
  - [ ] 23.4 Implement Super Admin analytics page: platform-wide counters (total orgs, agents, submissions by status), time-series charts (daily/weekly/monthly), auto-refresh every 60 seconds
    - _Requirements: 20.1, 20.2_
  - [ ] 23.5 Implement Sub-Admin management page: create/edit/deactivate sub-super-admin accounts with permission assignment
    - _Requirements: 18.1, 18.2, 18.5, 18.6_
  - [ ] 23.6 Implement Billing management page: define plans with premium features, assign plans to orgs with billing cycle dates, view billing overview table
    - _Requirements: 17.1, 17.2, 17.4_

- [ ] 24. Next.js — Org Admin dashboard (all 11 sections)
  - [ ] 24.1 Implement Org Admin login page: org_slug + email + password; route to role-restricted dashboard on success
    - _Requirements: 2.1, 2.6_
  - [ ] 24.2 Implement Form Builder section: drag-and-drop field list (up to 50 fields, 9 field types); save draft; publish (inline error if no fields); unpublish; duplicate; assign to agents
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9_
  - [ ] 24.3 Implement Submissions section: paginated table (50/page) with filters (status, form, agent, date range); accept button; reject button (modal requiring rejection reason 1–500 chars)
    - _Requirements: 4.1, 4.2, 4.3, 4.6_
  - [ ] 24.4 Implement Agents section: create agent form; agents table with status; suspend/reactivate actions
    - _Requirements: 5.1, 5.2, 5.4, 5.5, 5.6_
  - [ ] 24.5 Implement Admin Users section: create org_user with role assignment; edit roles; deactivate; show audit log of role changes
    - _Requirements: 6.1, 6.2, 6.4, 6.5, 6.8_
  - [ ] 24.6 Implement Live Analytics section: summary counters (total, accepted, rejected, pending) fed from REST + WebSocket live updates; per-form and per-agent breakdown tables; time-series charts with granularity selector
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5_
  - [ ] 24.7 Implement AI Reports section: form + date range + report type selector; trigger generation (show queued/processing/complete/failed status); display report text; download as PDF or Word
    - _Requirements: 8.1, 8.3, 8.4, 8.5, 8.6_
  - [ ] 24.8 Implement Data Management section: export form (form, date range, format); import CSV with schema validation feedback; delete submissions with irreversible confirmation dialog
    - _Requirements: 9.1, 9.3, 9.4, 9.5, 9.6_
  - [ ] 24.9 Implement Agent Issue Reports section: filterable list (status, agent, date range); detail view with attachments; status update form with allowed transitions and optional resolution note
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5_
  - [ ] 24.10 Implement Organization Settings section: update org name, logo, contact email, slug; notification preferences toggles; data retention policy input (1–3650 days)
    - _Requirements: 11.1, 11.2, 11.4, 11.5_
  - [ ] 24.11 Implement Notifications panel: bell icon with unread badge; dropdown list of notifications; mark read / mark all read; in-app banner for real-time events via WebSocket
    - _Requirements: 23.4, 23.5_

- [ ] 25. Checkpoint — Next.js dashboard tests
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 26. Flutter mobile app — project setup and authentication
  - [ ] 26.1 Scaffold Flutter project; add dependencies: `drift`, `sqlite3_flutter_libs`, `flutter_secure_storage`, `dio`, `firebase_messaging`, `provider` or `riverpod`; configure Drift database with `LocalSubmissions`, `LocalIssueReports`, and `SyncQueue` tables
    - _Requirements: 21.1_
  - [ ] 26.2 Implement login screen: org_slug + username + password fields; call `POST /api/auth/agent/login/`; store access + refresh tokens in `flutter_secure_storage`; route to agent dashboard on success; show error for unknown org or invalid credentials
    - _Requirements: 12.1, 12.2, 12.8, 12.9_
  - [ ] 26.3 Implement Dio interceptor: attach `Authorization: Bearer <access>` header; on 401 call `POST /api/auth/token/refresh/`; retry original request with new token; on refresh failure clear storage and redirect to login
    - _Requirements: 12.3, 12.4, 12.5_
  - [ ] 26.4 Implement logout: call `POST /api/auth/logout/` with refresh token, clear `flutter_secure_storage`, navigate to login screen
    - _Requirements: 12.6_
  - [ ] 26.5 Implement account lockout UI: after 5 failed login attempts disable login form for 15 minutes, display remaining wait duration
    - _Requirements: 12.10_

- [ ] 27. Flutter mobile app — form discovery and offline collection
  - [ ] 27.1 Implement "New Forms" dashboard section: call `GET /api/agent/forms/`, display forms not yet submitted with "pending collection" indicator; cache form schemas in Drift SQLite for offline use
    - _Requirements: 13.1_
  - [ ] 27.2 Implement form tap → popup (title, "Start Form Collection", "Cancel") → sequential field rendering; save each field value to Drift `LocalSubmissions` before advancing to next field
    - _Requirements: 13.2, 13.3, 13.4_
  - [ ] 27.3 Implement form submission: validate all required fields before submit; highlight empty required fields with validation message; on submit write to Drift + add to `SyncQueue`; if connected immediately attempt sync
    - _Requirements: 13.5, 13.6, 13.7, 13.8, 13.9, 13.10_
  - [ ] 27.4 Implement background sync service: monitor connectivity; on connection process `SyncQueue` in order calling `POST /api/agent/submissions/sync/`; on success mark `LocalSubmissions.status = synced`; on failure increment `retry_count`, compute `next_retry_at = now + min(30 * 2^retryCount, 600)s`; after max retries mark `sync_failed`
    - _Requirements: 13.11, 21.2, 21.3, 21.4, 21.6, 21.7_
  - [ ]* 27.5 Write property test for exponential backoff interval correctness (Property 11) — Dart fast_check
    - **Property 11: Exponential Backoff Interval Correctness** — for any retry attempt n >= 0, `computeBackoff(n) == min(30 * 2^n, 600)`; interval never exceeds 600 seconds
    - **Validates: Requirements 21.3**
  - [ ]* 27.6 Write property test for local deduplication in SyncQueue (Property 10) — Dart fast_check
    - **Property 10: Local Deduplication** — enqueuing the same submission UUID twice results in exactly one SyncQueue entry
    - **Validates: Requirements 21.8**

- [ ] 28. Flutter mobile app — submitted forms, verification status, and resubmission
  - [ ] 28.1 Implement "Submitted Forms" section: list submissions grouped by form title; per-submission row shows timestamp and verification status with color indicator (green=accepted, red=rejected, yellow=pending)
    - _Requirements: 14.1, 14.2, 14.3_
  - [ ] 28.2 Implement accepted submission detail: read-only view, no edit option
    - _Requirements: 14.4_
  - [ ] 28.3 Implement rejected submission detail: show rejection reason (or "No reason provided"); show Edit button; on Edit check if form is still published (show error if not); open form pre-filled with rejected data
    - _Requirements: 14.5, 14.6, 14.7_
  - [ ] 28.4 Implement resubmission: on submit write updated data to Drift, add to `SyncQueue`; sync when connected; server resets status to pending; handle offline resubmission
    - _Requirements: 14.8, 14.9, 14.10, 14.11_

- [ ] 29. Flutter mobile app — issue reporting and FCM push
  - [ ] 29.1 Implement "Report Issue" section: title (1–150 chars), description (1–2000 chars), up to 5 file attachments (image/PDF/doc ≤ 10 MB each); write to Drift `LocalIssueReports` + `SyncQueue`; sync when connected; display sync-pending indicator when offline
    - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5_
  - [ ] 29.2 Implement issue reports list: show status and resolution notes; sync latest from server when connected
    - _Requirements: 15.6, 15.7_
  - [ ] 29.3 Implement FCM integration: on login register FCM token via `PATCH /api/profile/` with `device_token`; handle foreground and background FCM messages; display in-app notification banner when app is open
    - _Requirements: 23.1, 23.5_

- [ ] 30. Final checkpoint — full end-to-end tests
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Checkpoints at tasks 6, 16, 21, 25, and 30 ensure incremental validation
- Property tests use `hypothesis` (Python/Django) and `fast_check` (Dart/Flutter)
- Unit tests validate specific examples and edge cases; property tests validate universal correctness guarantees
- All Celery tasks use `max_retries=3`; push notification failures never block the underlying business operation

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "2.2", "2.3", "2.4", "2.5"] },
    { "id": 2, "tasks": ["2.6", "3.1", "3.2", "3.3", "3.4", "3.5", "3.6"] },
    { "id": 3, "tasks": ["3.7", "4.1", "4.2"] },
    { "id": 4, "tasks": ["4.3", "5.1", "5.4", "5.6", "5.7", "5.9", "5.11", "5.12"] },
    { "id": 5, "tasks": ["5.2", "5.3", "5.5", "5.8", "5.10", "7.1", "8.1", "9.1", "10.1", "10.3", "10.4", "11.1", "11.2", "11.3", "11.4", "12.1", "13.1", "13.4", "14.1", "15.1", "15.2", "15.3", "17.1", "17.2", "17.4", "17.6", "18.1", "18.3", "18.4", "19.1", "19.2", "19.3", "20.1", "20.2", "20.3", "20.4"] },
    { "id": 6, "tasks": ["7.2", "7.3", "7.4", "7.5", "7.6", "8.2", "8.3", "8.4", "9.2", "9.4", "10.2", "11.5", "11.6", "12.2", "13.2", "13.6", "13.7", "15.4", "17.3", "17.5", "18.2", "18.5"] },
    { "id": 7, "tasks": ["9.3", "9.5", "12.3", "13.3", "13.5"] },
    { "id": 8, "tasks": ["22.1"] },
    { "id": 9, "tasks": ["22.2", "22.3", "22.4"] },
    { "id": 10, "tasks": ["23.1", "23.2", "23.3", "23.4", "23.5", "23.6"] },
    { "id": 11, "tasks": ["24.1", "24.2", "24.3", "24.4", "24.5", "24.6", "24.7", "24.8", "24.9", "24.10", "24.11"] },
    { "id": 12, "tasks": ["26.1"] },
    { "id": 13, "tasks": ["26.2", "26.3", "26.4", "26.5"] },
    { "id": 14, "tasks": ["27.1", "27.2", "27.3"] },
    { "id": 15, "tasks": ["27.4", "27.5", "27.6", "28.1", "28.2", "28.3"] },
    { "id": 16, "tasks": ["28.4", "29.1", "29.2", "29.3"] }
  ]
}
```
