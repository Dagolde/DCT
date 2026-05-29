# Requirements Document

## Introduction

DCT (Data Collection Tool) is a multi-tenant SaaS platform for structured data collection, modeled after tools like ODK and KoboCollect but with significant improvements. The platform serves three distinct user tiers: a Super Admin who manages the entire platform, Organization Admins (tenants) who create and manage data collection forms and agents, and Field Agents who collect data via a Flutter mobile app. Key differentiators include role-based access control, live analytics, AI-powered report generation via Grok AI, an offline-first mobile experience with sync, a data verification workflow, and a billing system for premium features.

The backend is built with Django + Django REST Framework, the web dashboard with React or Next.js, the mobile app with Flutter, and the database is PostgreSQL with multi-tenant isolation.

---

## Glossary

- **DCT**: Data Collection Tool — the name of the platform.
- **Platform**: The entire DCT system including backend, web dashboards, and mobile app.
- **Super_Admin**: The highest-privilege user who manages the entire DCT platform.
- **Sub_Super_Admin**: A user created by the Super_Admin with a subset of super-admin privileges.
- **Organization**: A registered tenant on the platform (e.g., an NGO, research agency, or company).
- **Org_Admin**: An administrative user belonging to an Organization, with a role assigned by the Organization owner.
- **Agent**: A field data collector who uses the Flutter mobile app to fill and submit forms.
- **Form**: A structured data collection template created by an Org_Admin.
- **Submission**: A completed Form filled out and submitted by an Agent.
- **Tenant**: Synonym for Organization; each tenant has isolated data and configuration.
- **RBAC**: Role-Based Access Control — the mechanism restricting user access by assigned role.
- **Role**: A named set of permissions assigned to an Org_Admin user.
- **Sync**: The process of uploading locally stored Submissions from the mobile app to the server.
- **Offline_Store**: Local device storage on the Agent's mobile device used when no internet is available.
- **Verification**: The accept/reject workflow applied by Org_Admins to Submissions.
- **Grok_AI**: The AI service used to generate narrative reports from collected data.
- **Billing_System**: The module managing subscription plans and premium feature access for Organizations.
- **Impersonation**: The ability of a Super_Admin to log into an Organization's dashboard as that Organization.
- **Dashboard**: The web-based administrative interface for Org_Admins or Super_Admins.
- **API**: The Django REST Framework backend that serves both the Dashboard and the mobile app.
- **JWT**: JSON Web Token — the authentication token mechanism used by the Platform.

---

## Requirements

---

### Requirement 1: Multi-Tenant Organization Registration

**User Story:** As an organization representative, I want to register my organization on DCT, so that my team can use the platform as an isolated tenant with its own data and configuration.

#### Acceptance Criteria

1. THE Platform SHALL provide a public registration endpoint where an organization representative submits an organization name, a unique organization URL slug, an admin email address, and a password of at least 8 characters.
2. WHEN an organization registration is submitted, THE Platform SHALL create a new Tenant record, an owner Org_Admin account linked to that Tenant, and an isolated data namespace in the PostgreSQL database.
3. WHEN an organization URL slug is already taken, THE Platform SHALL return a validation error that explicitly identifies the slug conflict by name.
4. WHEN a registration is completed successfully, THE Platform SHALL send a verification email to the submitted admin email address before activating the account; the account SHALL remain inactive until the email link is clicked.
5. THE Platform SHALL enforce that each Organization has a unique URL slug of between 3 and 63 lowercase alphanumeric characters or hyphens.
6. IF any of the four required registration fields (organization name, URL slug, admin email, or password) are absent or invalid, THEN THE Platform SHALL return field-level validation errors identifying each failing field by name.
7. IF the submitted admin email address is already registered to an existing account, THEN THE Platform SHALL return a field-level validation error identifying the email conflict.
8. THE Platform SHALL ensure that data belonging to one Tenant is never accessible to another Tenant through any API endpoint, and SHALL return an HTTP 403 Forbidden response when a cross-tenant access attempt is detected.

---

### Requirement 2: Organization Admin Authentication and Role-Based Routing

**User Story:** As an Org_Admin, I want to log in through a single login page and be routed to the dashboard sections relevant to my role, so that I only see and access what I am permitted to do.

#### Acceptance Criteria

1. THE Platform SHALL provide a single web login page for all Org_Admin users within an Organization.
2. WHEN an Org_Admin submits valid credentials, THE Platform SHALL issue a JWT access token with a validity of 15 minutes and a refresh token with a validity of 30 days, both scoped to that Org_Admin's Tenant.
3. WHEN an Org_Admin submits invalid credentials, THE Platform SHALL return an authentication error without revealing whether the email or password was incorrect.
4. WHEN an Org_Admin's JWT access token expires and the refresh token is still valid, THE Platform SHALL use the refresh token to issue a new access token without requiring re-login.
5. IF the refresh token has expired, THEN THE Platform SHALL require the Org_Admin to log in again with their credentials.
6. WHEN an Org_Admin submits valid credentials, THE Dashboard SHALL route the Org_Admin to a view that displays only the sections permitted by the Org_Admin's assigned Role.
7. WHEN an Org_Admin attempts to access a Dashboard section not permitted by their Role, THE Dashboard SHALL redirect them to an access-denied page.
8. WHEN an Org_Admin attempts to call an API endpoint not permitted by their Role, THE API SHALL return an HTTP 403 Forbidden response.
9. IF an Org_Admin submits invalid credentials 5 consecutive times, THEN THE Platform SHALL lock the account for 15 minutes and return an error indicating the account is temporarily locked and the remaining wait duration.
10. THE Platform SHALL support a minimum of the following built-in roles: Owner, Manager, Data_Reviewer, Analytics_Viewer, and Agent_Manager, each with a documented permission set.
11. WHERE custom roles are configured by the Organization owner, THE Platform SHALL enforce the custom permission set for those roles on every API request.

---

### Requirement 3: Organization Admin Dashboard — Form Management

**User Story:** As an Org_Admin with form creation permissions, I want to create, manage, and publish data collection forms, so that agents can use them in the field.

#### Acceptance Criteria

1. THE Dashboard SHALL provide a form builder interface where an Org_Admin can add, reorder, and remove up to 50 fields of types: short text, long text, number, date, single-choice, multiple-choice, file upload, GPS coordinates, and image capture.
2. WHEN a Form is saved, THE Platform SHALL persist the Form definition under the Org_Admin's Tenant and assign it a unique Form ID.
3. WHEN a Form is published, THE Platform SHALL make it available to all Agents belonging to the same Tenant.
4. WHEN a Form is unpublished or deleted, THE Platform SHALL remove it from the Agent's available form list and prevent new Submissions against it; Submissions already in progress at the time of unpublishing SHALL not be affected.
5. THE Dashboard SHALL display a list of all Forms created within the Tenant, showing form title, creation date, published status, and submission count.
6. THE Platform SHALL allow saving a Form with zero fields as a draft that can be populated later before publication.
7. IF a Form contains no fields when a publish action is attempted, THEN THE Platform SHALL display an inline validation error in the form builder and prevent publication.
8. THE Platform SHALL allow an Org_Admin to duplicate an existing Form, creating a new draft Form with the title prefixed "Copy of [original title]" and all fields copied.
9. IF a Form title is absent or exceeds 100 characters, THEN THE Platform SHALL return a field-level validation error and prevent saving.

---

### Requirement 4: Organization Admin Dashboard — Submission Verification

**User Story:** As an Org_Admin with data review permissions, I want to accept or reject submitted form data, so that only verified data is used in analytics and reports.

#### Acceptance Criteria

1. THE Dashboard SHALL display a paginated list (up to 50 Submissions per page) of all Submissions for the Tenant, showing agent name, form title, submission timestamp, and current verification status (Pending, Accepted, Rejected).
2. WHEN an Org_Admin selects a Submission and clicks Accept, THE Platform SHALL update the Submission status to Accepted and record the reviewing Org_Admin's ID and the acceptance timestamp.
3. WHEN an Org_Admin selects a Submission and clicks Reject, THE Dashboard SHALL prompt for a rejection reason of between 1 and 500 non-blank characters before proceeding.
4. WHEN a valid rejection reason is submitted, THE Platform SHALL update the Submission status to Rejected, record the reason and the reviewing Org_Admin's ID, and enqueue a push notification to the submitting Agent.
5. WHEN a Submission is rejected, THE Platform SHALL send a push notification to the Agent's mobile device indicating the form title and rejection reason; IF push notification delivery fails, THE Platform SHALL log the failure and the rejection outcome SHALL still be persisted.
6. THE Dashboard SHALL allow an Org_Admin to filter Submissions by status, form title, agent name, and date range.
7. WHEN a Submission is Accepted, THE Platform SHALL include it in live analytics calculations.
8. WHEN a Submission is Rejected, THE Platform SHALL exclude it from analytics until it is resubmitted and Accepted.

---

### Requirement 5: Organization Admin Dashboard — Agent Management

**User Story:** As an Org_Admin with agent management permissions, I want to create and manage agent accounts, so that field agents can log in and collect data.

#### Acceptance Criteria

1. THE Dashboard SHALL provide an interface for an Org_Admin to create Agent accounts by entering a full name (1–100 characters), a unique username (3–50 alphanumeric characters), and an initial password of at least 8 characters, scoped to the Org_Admin's Tenant.
2. WHEN an Agent account is created, THE Platform SHALL associate the Agent with the creating Org_Admin's Tenant and send the Agent their login credentials via email or SMS.
3. IF the submitted username is already taken within the Tenant, THEN THE Platform SHALL return a field-level validation error identifying the conflict before creating the account.
4. THE Dashboard SHALL display a list of all Agents in the Tenant, showing full name, username, registration date, last login date, and account status (Active, Suspended).
5. WHEN an Org_Admin suspends an Agent account, THE Platform SHALL immediately mark the account as Suspended and begin invalidating all active JWT tokens for that Agent, preventing new logins regardless of whether token invalidation has fully completed.
6. WHEN an Org_Admin reactivates a suspended Agent account, THE Platform SHALL allow the Agent to log in again.
7. THE Platform SHALL prevent an Agent from being assigned to more than one Tenant simultaneously.

---

### Requirement 6: Organization Admin Dashboard — Admin User Management with RBAC

**User Story:** As an Organization owner, I want to create admin user accounts and assign roles to them, so that I can delegate responsibilities with appropriate access controls.

#### Acceptance Criteria

1. WHEN the Organization owner creates a new Org_Admin account, THE Dashboard SHALL require a full name (1–100 characters), a valid email address, and at least one assigned Role; IF the email is malformed or already registered, THE Platform SHALL return a field-level validation error.
2. WHEN a new Org_Admin account is created, THE Platform SHALL send an invitation email with a one-time password setup link valid for 48 hours.
3. IF the Org_Admin attempts to use an expired invitation link, THEN THE Platform SHALL display an error message and offer to resend a new invitation link.
4. WHEN the Organization owner edits the Role assignments of an existing Org_Admin account, THE Platform SHALL apply the new permissions on the next API request made by that Org_Admin without requiring re-login; the audit log SHALL record the complete set of roles before and after the change.
5. WHEN the Organization owner deactivates an Org_Admin account and the owner holds the deactivate_admin permission, THE Platform SHALL immediately revoke all active sessions for that account.
6. IF the requesting owner does not hold the deactivate_admin permission, THEN THE Platform SHALL return an HTTP 403 Forbidden response and leave all sessions active.
7. THE Platform SHALL prevent an Org_Admin from modifying their own Role or deactivating their own account.
8. THE Platform SHALL maintain an audit log of all Role assignment changes, recording the actor, the target account, the complete set of roles before the change, the complete set of roles after the change, and the timestamp.

---

### Requirement 7: Organization Admin Dashboard — Live Analytics

**User Story:** As an Org_Admin with analytics permissions, I want to view live analytics as soon as data is synced, so that I can monitor data collection progress in real time.

#### Acceptance Criteria

1. WHILE an Org_Admin with analytics permission is viewing the analytics section, THE Dashboard SHALL display total Submissions, Accepted Submissions, Rejected Submissions, and Pending Submissions for the Tenant.
2. WHEN a new Submission is synced to the server, THE Dashboard SHALL update all analytics counters and per-form and per-agent breakdowns within 5 seconds without requiring a full page reload.
3. THE Dashboard SHALL display a per-form breakdown of submission counts and acceptance rates, where acceptance rate is defined as the ratio of Accepted Submissions to total Submissions expressed as a percentage.
4. THE Dashboard SHALL display a per-agent breakdown of submission counts and last activity timestamp, where last activity timestamp is the timestamp of the Agent's most recently synced Submission.
5. THE Dashboard SHALL provide time-series charts of submission volume filterable by form, agent, date range, and verification status, with granularity options of daily, weekly, and monthly.
6. THE Platform SHALL calculate analytics exclusively from data belonging to the requesting Org_Admin's Tenant.

---

### Requirement 8: Organization Admin Dashboard — AI Report Generation

**User Story:** As an Org_Admin, I want to generate narrative reports from collected data using Grok AI, so that I can quickly produce human-readable summaries for stakeholders.

#### Acceptance Criteria

1. THE Dashboard SHALL provide a report generation interface where an Org_Admin selects a Form, a date range, and a report type (Summary, Detailed, Trend Analysis).
2. WHEN a report generation request is submitted, THE Platform SHALL retrieve the relevant Accepted Submissions, format them as a structured prompt, and send the prompt to the Grok_AI API.
3. IF the selected Form and date range yield zero Accepted Submissions, THEN THE Platform SHALL display an informational message stating there is no data to report and SHALL NOT send a request to the Grok_AI API.
4. WHEN the Grok_AI API returns a successful response, THE Platform SHALL display the report text in the Dashboard and allow the Org_Admin to download it as a PDF or Word document.
5. WHEN the Grok_AI API returns a partial or error response, THE Platform SHALL display whatever text is available and indicate that the report may be incomplete.
6. IF the Grok_AI API returns no response or times out after 30 seconds, THEN THE Platform SHALL display a descriptive error message and allow the Org_Admin to retry.
7. THE Platform SHALL only include Accepted Submissions in AI report generation inputs.
8. THE Platform SHALL log each report generation request with the requesting Org_Admin's ID, the selected Form ID, the date range, the report type, and the timestamp, without storing the full AI-generated text.

---

### Requirement 9: Organization Admin Dashboard — Data Management

**User Story:** As an Org_Admin with data management permissions, I want to export, import, and delete collected data, so that I can integrate DCT data with other tools and manage storage.

#### Acceptance Criteria

1. THE Dashboard SHALL allow an Org_Admin to export Submissions for a selected Form and date range as a CSV file or an Excel (.xlsx) file.
2. WHEN an export is requested, THE Platform SHALL generate the file asynchronously and notify the Org_Admin via email with a download link valid for 24 hours.
3. THE Dashboard SHALL allow an Org_Admin to import data from a CSV file conforming to a Form's field schema, creating Submission records with a status of Pending.
4. WHEN an import file is processed and all rows are valid, THE Platform SHALL import all rows and return a summary report stating the total rows processed and the number successfully imported.
5. WHEN an import file contains rows with missing required fields, type mismatches, or malformed values, THE Platform SHALL abort the entire import operation, import no rows, and return an error summary report listing the row numbers, field names, and error descriptions for each invalid row.
6. THE Dashboard SHALL allow an Org_Admin to permanently delete selected Submissions after displaying a confirmation dialog stating the action is irreversible.
7. WHEN Submissions are deleted, THE Platform SHALL remove them from all analytics calculations and AI report inputs within 60 seconds of the deletion being confirmed.
8. IF an export or import request targets data outside the requesting Org_Admin's Tenant, THEN THE Platform SHALL reject the request with an HTTP 403 Forbidden response and return no data.

---

### Requirement 10: Organization Admin Dashboard — Agent Issue Reports

**User Story:** As an Org_Admin, I want to view issue reports submitted by agents during data collection, so that I can identify and resolve field problems.

#### Acceptance Criteria

1. THE Dashboard SHALL display a filterable list of all issue reports submitted by Agents in the Tenant, showing agent name, report title, submission timestamp, and status (Open, In Progress, Resolved); the list SHALL support filtering by status, agent name, and date range.
2. THE Dashboard SHALL allow an Org_Admin to open an issue report and view its full description and any attached media (up to 5 attachments per report).
3. WHEN an Org_Admin updates the status of an issue report, THE Dashboard SHALL require the status to follow the allowed transitions: Open → In Progress, Open → Resolved, In Progress → Resolved; invalid transitions SHALL be rejected with a validation error.
4. WHEN an Org_Admin updates the status of an issue report and includes a resolution note, THE Platform SHALL save the note and notify the submitting Agent via push notification with the new status and resolution note.
5. WHEN an Org_Admin updates the status of an issue report without a resolution note, THE Platform SHALL save the status change and notify the submitting Agent via push notification with the new status only.
6. IF push notification delivery fails when notifying the Agent of a status update, THE Platform SHALL log the failure and the status update SHALL still be persisted.

---

### Requirement 11: Organization Profile and Settings

**User Story:** As an Organization owner, I want to manage my organization's profile and platform settings, so that the platform reflects my organization's identity and operational preferences.

#### Acceptance Criteria

1. THE Dashboard SHALL allow the Organization owner to update the organization name, logo (JPEG, PNG, or SVG, max 2 MB), contact email, and organization URL slug.
2. IF the new organization URL slug is already taken by another Organization, THEN THE Platform SHALL return a field-level validation error and reject the change.
3. WHEN the organization URL slug is changed to a valid, unique value, THE Platform SHALL update all Agent login references to the new slug within 1 minute and redirect requests from the old slug for 30 days.
4. THE Dashboard SHALL allow the Organization owner to configure notification preferences, specifying which of the following events trigger email and/or push notifications: Submission received, Submission accepted, Submission rejected, Agent account created, data export ready, and issue report status updated.
5. THE Dashboard SHALL allow the Organization owner to configure a data retention policy specifying the number of days (between 1 and 3650) after which Submissions are automatically archived; archived Submissions are read-only and excluded from active analytics, exports, and AI report inputs.
6. WHEN a data retention policy is set or updated, THE Platform SHALL immediately exclude Submissions older than the configured threshold from active analytics.
7. WHEN the daily scheduled archival process runs, THE Platform SHALL move all Submissions that have exceeded the retention threshold to archived status.

---

### Requirement 12: Agent Mobile App — Authentication

**User Story:** As a field agent, I want to log in to the mobile app using my organization's name or URL and my credentials, so that I can access my assigned forms.

#### Acceptance Criteria

1. THE Mobile_App SHALL provide a login screen where the Agent enters an organization URL or organization name, a username, and a password.
2. WHEN the Agent submits valid credentials, THE Mobile_App SHALL receive a JWT access token and a refresh token with a validity period of 30 days and store both tokens in the device's encrypted storage.
3. WHEN the JWT access token expires and the refresh token is valid, THE Mobile_App SHALL automatically use the refresh token to obtain a new access token without prompting the Agent to log in again.
4. IF the refresh token exchange fails for any reason, THEN THE Mobile_App SHALL immediately log the Agent out, clear all tokens from device storage, and return to the login screen.
5. WHILE the stored refresh token remains valid and has not been explicitly revoked, THE Mobile_App SHALL keep the Agent logged in without requiring re-entry of credentials.
6. WHEN the Agent taps Logout, THE Mobile_App SHALL invalidate the refresh token on the server, clear all tokens from device storage, and return to the login screen.
7. WHEN an authenticated Agent navigates to the login screen, THE Mobile_App SHALL redirect them to the Agent dashboard without requiring re-entry of credentials.
8. IF the Agent enters an unrecognized organization URL or name, THEN THE Mobile_App SHALL display an error message stating the organization was not found.
9. IF the Agent enters incorrect credentials, THEN THE Mobile_App SHALL display an error message indicating the credentials are invalid without revealing whether the username or password was incorrect.
10. IF the Agent submits invalid credentials 5 consecutive times, THEN THE Mobile_App SHALL lock the login form for 15 minutes and display a message indicating the account is temporarily locked and the remaining wait duration.

---

### Requirement 13: Agent Mobile App — Form Discovery and Collection

**User Story:** As a field agent, I want to see all forms assigned to me and start collecting data, so that I can fulfill my data collection tasks in the field.

#### Acceptance Criteria

1. THE Mobile_App SHALL display a dashboard section titled "New Forms" listing all published Forms assigned to the Agent's Tenant for which the Agent has not yet submitted a response, showing each Form's title with a "pending collection" state indicator.
2. WHEN the Agent taps a Form, THE Mobile_App SHALL display a popup with the Form title, a "Start Form Collection" button, and a "Cancel" button.
3. WHEN the Agent taps "Start Form Collection", THE Mobile_App SHALL open the Form and present each field sequentially according to the Form definition.
4. WHEN the Agent advances past a field, THE Mobile_App SHALL save the entered value for that field to the Offline_Store before displaying the next field, so that no data is lost if the app is closed or the device loses power.
5. WHEN the Agent completes all fields and taps Submit, THE Mobile_App SHALL validate that all required fields are filled before allowing submission.
6. IF a required field is empty when the Agent attempts to submit, THEN THE Mobile_App SHALL highlight the empty field and display a validation message.
7. THE Mobile_App SHALL allow the Agent to edit any field in a Form entry before it is submitted to the server.
8. WHEN the device has an active internet connection and the Agent submits a Form entry, THE Mobile_App SHALL immediately upload the Submission to the server.
9. IF the upload fails, THEN THE Mobile_App SHALL store the Submission in the Offline_Store, display a "Pending Sync" indicator, and retry automatically when connectivity is restored.
10. WHEN the device has no internet connection and the Agent submits a Form entry, THE Mobile_App SHALL store the Submission in the Offline_Store and display a "Pending Sync" indicator.
11. WHEN the device regains internet connectivity, THE Mobile_App SHALL automatically sync all pending Offline_Store Submissions to the server without requiring Agent interaction; IF the sync attempt fails, THE Mobile_App SHALL retain the Submission in the Offline_Store and display a "Sync Failed" indicator.

---

### Requirement 14: Agent Mobile App — Submitted Forms and Verification Status

**User Story:** As a field agent, I want to see the status of my submitted forms and edit rejected ones, so that I can correct and resubmit data that was rejected by the admin.

#### Acceptance Criteria

1. THE Mobile_App SHALL display a dashboard section titled "Submitted Forms" listing all Submissions made by the Agent, grouped by Form title.
2. WHEN the Agent taps a Form title in the Submitted Forms section, THE Mobile_App SHALL display a list of all Submissions for that Form, each showing the submission timestamp and verification status.
3. THE Mobile_App SHALL display Accepted Submissions with a green indicator, Rejected Submissions with a red indicator, and Pending Submissions with a yellow indicator.
4. WHEN the Agent taps an Accepted Submission, THE Mobile_App SHALL display the Submission data in read-only mode with no edit option.
5. WHEN the Agent taps a Rejected Submission, THE Mobile_App SHALL display the Submission data with an Edit button and the rejection reason provided by the Org_Admin; IF no rejection reason was recorded, THE Mobile_App SHALL display "No reason provided" in place of the rejection reason.
6. WHEN the Agent taps Edit on a Rejected Submission and the original Form is still published, THE Mobile_App SHALL open the Form pre-filled with the rejected data, allowing the Agent to modify fields and resubmit.
7. IF the Agent taps Edit on a Rejected Submission and the original Form has been unpublished or deleted, THEN THE Mobile_App SHALL display an error message stating the form is no longer available and SHALL NOT open the form for editing.
8. WHEN a resubmitted Submission is uploaded to the server, THE Platform SHALL reset the Submission status to Pending.
9. WHEN a Submission status is reset to Pending, THE Platform SHALL send a push notification to the reviewing Org_Admin indicating the form title and that a resubmission is awaiting review; THE Platform SHALL prevent resubmissions from being set to any status other than Pending.
10. WHEN the Agent resubmits a Rejected Submission while offline, THE Mobile_App SHALL store the resubmission in the Offline_Store and sync it automatically when connectivity is restored.
11. THE Mobile_App SHALL retain a local copy of all Submissions in the Offline_Store regardless of sync status, including both synced and unsynced Submissions.

---

### Requirement 15: Agent Mobile App — Issue Reporting

**User Story:** As a field agent, I want to submit issue reports about problems I encounter during data collection, so that my organization's admin can be informed and take action.

#### Acceptance Criteria

1. THE Mobile_App SHALL provide a dashboard section titled "Report Issue" where the Agent can create a new issue report.
2. WHEN creating an issue report, THE Mobile_App SHALL allow the Agent to enter a report title (1–150 characters), a description (1–2000 characters), and optionally attach up to 5 files of type image, PDF, or document, each no larger than 10 MB.
3. WHEN the Agent submits an issue report and the Offline_Store write fails, THE Mobile_App SHALL display an error message, not save the report, and require the Agent to retry manually.
4. WHEN the Agent submits an issue report and the Offline_Store write succeeds and the device is connected, THE Mobile_App SHALL immediately upload the report to the server.
5. WHEN the Agent submits an issue report and the Offline_Store write succeeds and the device is offline, THE Mobile_App SHALL retain the report in the Offline_Store and display a sync-pending indicator; the report SHALL be uploaded automatically when connectivity is restored.
6. THE Mobile_App SHALL display a list of previously submitted issue reports with their current status (Open, In Progress, Resolved) and any resolution notes from the Org_Admin.
7. WHEN the Agent opens the issue report list while connected to the internet, THE Mobile_App SHALL sync the latest status and resolution notes from the server before rendering the list.

---

### Requirement 16: Super Admin Dashboard — Organization Management

**User Story:** As a Super_Admin, I want to create, suspend, and delete organization accounts, so that I can manage which tenants have access to the platform.

#### Acceptance Criteria

1. THE Super_Admin_Dashboard SHALL display a list of all registered Organizations, showing organization name, URL slug, registration date, number of Agents, and account status (Active, Suspended, Deleted).
2. WHEN the Super_Admin creates a new Organization account by entering an organization name, URL slug, and owner email address, THE Platform SHALL create the Organization and send an invitation email to the owner; IF the URL slug or email is already taken, THE Platform SHALL return a field-level validation error identifying the conflict.
3. WHEN the Super_Admin suspends an Organization, THE Platform SHALL invalidate all active sessions for all Org_Admins and Agents belonging to that Organization within 30 seconds and prevent new logins.
4. WHEN the Super_Admin reactivates a suspended Organization, THE Platform SHALL allow Org_Admins and Agents of that Organization to log in again.
5. WHEN the Super_Admin initiates deletion of an Organization, THE Platform SHALL require the Super_Admin to confirm by typing the exact organization name; only after successful confirmation SHALL THE Platform set the Organization status to Deleted and begin permanently deleting all Tenant data asynchronously.
6. THE Super_Admin_Dashboard SHALL display aggregate statistics including total registered Organizations, total active Agents across all Organizations, and total Submissions across all Organizations; these statistics SHALL be refreshed at least every 60 seconds.

---

### Requirement 17: Super Admin Dashboard — Billing System

**User Story:** As a Super_Admin, I want to manage billing plans and assign them to organizations, so that organizations can access premium features based on their subscription.

#### Acceptance Criteria

1. THE Super_Admin_Dashboard SHALL allow the Super_Admin to define subscription plans with a plan name (1–100 characters), a monthly price (0.00–999,999.99), and a list of up to 50 included premium features, each individually flagged as premium-only.
2. WHEN the Super_Admin assigns a subscription plan to an Organization, THE Platform SHALL apply the plan starting from the specified billing cycle start date; if the Organization already has an active plan, the new plan SHALL take effect at the start of the next billing cycle.
3. WHEN an Organization's subscription expires at 23:59:59 on the last day of the billing cycle, THE Platform SHALL restrict access to all premium-only features for that Organization's Org_Admins and Agents and display a non-dismissible subscription renewal prompt on their Dashboard until a new plan is assigned.
4. THE Super_Admin_Dashboard SHALL display a billing overview showing each Organization's current plan, billing cycle start and end dates, and payment status (Active, Free, Overdue, Expired).
5. THE Platform SHALL log all billing plan changes with the Super_Admin's ID, the affected Organization, the old plan, the new plan, and the timestamp.
6. IF an Organization is on a free plan, THEN THE Platform SHALL restrict access to all features flagged as premium-only in the plan definition, regardless of any premium features previously accessible under a prior paid plan.

---

### Requirement 18: Super Admin Dashboard — Sub-Super-Admin Management

**User Story:** As a Super_Admin, I want to create sub-super-admin accounts with assigned roles, so that I can delegate platform management responsibilities.

#### Acceptance Criteria

1. THE Super_Admin_Dashboard SHALL allow the Super_Admin to create Sub_Super_Admin accounts by entering a full name, email address, and assigning at least one super-admin permission from the platform's defined permission set.
2. WHEN a Sub_Super_Admin account is created, THE Platform SHALL send an invitation email with a one-time password setup link valid for 48 hours.
3. IF the submitted email address is already registered to an existing account, THEN THE Platform SHALL return a field-level validation error identifying the conflict before creating the account.
4. IF a Sub_Super_Admin attempts to use an expired invitation link, THEN THE Platform SHALL display an error message and offer to resend a new invitation link.
5. WHEN the Super_Admin edits the permission set of an existing Sub_Super_Admin account, THE Platform SHALL require at least one permission to remain assigned and apply the new permissions on the next API request without requiring re-login.
6. WHEN the Super_Admin deactivates a Sub_Super_Admin account, THE Platform SHALL immediately revoke all active sessions for that account.
7. IF session revocation fails due to network or system issues, THEN THE Platform SHALL still mark the account as deactivated and clean up any remaining sessions within 5 minutes.
8. THE Platform SHALL always allow the Super_Admin to deactivate any Sub_Super_Admin account regardless of the Sub_Super_Admin's specific permission configuration.

---

### Requirement 19: Super Admin Dashboard — Organization Impersonation

**User Story:** As a Super_Admin, I want to log in to an organization's dashboard as that organization, so that I can provide support and investigate issues without needing the organization's credentials.

#### Acceptance Criteria

1. THE Super_Admin_Dashboard SHALL provide an "Impersonate" action for each Active Organization in the organization list; the action SHALL NOT be available for Suspended or Deleted Organizations.
2. WHEN the Super_Admin initiates impersonation of an Organization, THE Platform SHALL issue a time-limited impersonation token scoped to that Organization's Tenant, valid for a maximum of 2 hours.
3. WHEN the Super_Admin is impersonating an Organization, THE Dashboard SHALL display a persistent, non-dismissible banner indicating that the session is an impersonation session and showing the Super_Admin's identity.
4. WHEN the Super_Admin ends the impersonation session, THE Platform SHALL invalidate the impersonation token within 5 seconds and return the Super_Admin to the Super_Admin_Dashboard.
5. THE Platform SHALL log all impersonation sessions with the Super_Admin's ID, the impersonated Organization's ID, the session start time, and the session end time.
6. THE Platform SHALL prevent impersonation tokens from being used to access Super_Admin_Dashboard endpoints, returning HTTP 403 Forbidden if attempted.
7. WHEN an impersonation token expires after 2 hours, THE Platform SHALL automatically end the impersonation session, invalidate the token, and redirect the browser to the Super_Admin_Dashboard login page.

---

### Requirement 20: Super Admin Dashboard — Platform Analytics and Reporting

**User Story:** As a Super_Admin, I want to view platform-wide analytics and generate reports, so that I can monitor overall system health and usage.

#### Acceptance Criteria

1. THE Super_Admin_Dashboard SHALL display platform-wide analytics including total Organizations, total Agents, total Submissions, and total Submissions broken down by verification status (Pending, Accepted, Rejected).
2. THE Super_Admin_Dashboard SHALL display time-series charts of new Organization registrations, new Agent registrations, and Submission volumes over configurable date ranges with granularity options of daily, weekly, and monthly.
3. THE Super_Admin_Dashboard SHALL allow the Super_Admin to generate a platform usage report for a selected date range, exportable as CSV or PDF.
4. WHEN a report generation request is submitted, THE Platform SHALL compile the data asynchronously and notify the Super_Admin via email with a download link valid for 24 hours upon successful completion.
5. IF report compilation fails or is never completed, THEN THE Platform SHALL NOT send a notification email and SHALL log the failure with a timestamp and error reason.
6. THE Super_Admin_Dashboard SHALL display the status of pending report generation requests (Queued, Processing, Complete, Failed) so the Super_Admin can monitor progress without polling their email.

---

### Requirement 21: Offline-First Data Sync

**User Story:** As a field agent working in areas with unreliable connectivity, I want my data to be saved locally and synced automatically when connectivity is restored, so that I never lose collected data.

#### Acceptance Criteria

1. WHEN the Agent creates a Form entry, Submission, or issue report, THE Mobile_App SHALL write the record to the Offline_Store within 1 second, regardless of network availability; IF the Offline_Store write fails, THE Mobile_App SHALL display an error message and not proceed with the operation.
2. WHEN the Mobile_App detects an active internet connection, THE Mobile_App SHALL attempt to sync all unsynced records from the Offline_Store to the server.
3. WHEN a sync attempt fails due to a network error, THE Mobile_App SHALL retry the sync using exponential backoff starting at 30 seconds, doubling on each failure, with a maximum retry interval of 10 minutes.
4. WHEN a Submission is successfully synced to the server and the server confirms receipt, THE Mobile_App SHALL update the local record's status to Synced.
5. WHEN the local status update after a successful sync fails, THE Platform SHALL treat the sync as successful and leave the local status unchanged until the next sync cycle resolves it.
6. THE Mobile_App SHALL display the sync status of each Submission (Synced, Pending Sync, Sync Failed) in the Submitted Forms section.
7. WHEN a sync attempt exhausts all retries without success, THE Mobile_App SHALL mark the local record's status as Sync Failed and display a Sync Failed indicator to the Agent.
8. THE Platform SHALL deduplicate Submissions on the server side using a client-generated unique Submission ID, so that retried sync attempts do not create duplicate records.

---

### Requirement 22: Security and Data Isolation

**User Story:** As a platform operator, I want all tenant data to be strictly isolated and all communications to be encrypted, so that no organization can access another's data and all data in transit is protected.

#### Acceptance Criteria

1. THE API SHALL enforce Tenant-scoped data access on every endpoint by validating the requesting user's Tenant ID against the requested resource's Tenant ID; IF a mismatch is detected, THE API SHALL return an HTTP 403 Forbidden response.
2. THE Platform SHALL transmit all data between clients (Dashboard and Mobile_App) and the API exclusively over HTTPS with TLS 1.2 or higher.
3. THE Platform SHALL store all passwords using a cryptographic hashing algorithm with a per-user salt (bcrypt or Argon2).
4. THE Platform SHALL store JWT refresh tokens in the database and invalidate them within 1 second upon logout or account suspension.
5. THE API SHALL enforce rate limiting of 100 requests per minute per authenticated user by default; operator-configurable higher limits or burst capacity up to 500 requests per minute may be set for specific operations (such as bulk data imports or real-time dashboard polling) or elevated user roles; unauthenticated IP addresses SHALL be limited to 20 requests per minute.
6. THE Platform SHALL validate and sanitize all user-supplied input on the server side before processing or persisting it; IF input fails validation, THE API SHALL return an HTTP 400 Bad Request response without processing the request.
7. IF a JWT token is presented that has been invalidated, tampered with, expired, or is otherwise deemed invalid by the Platform's security policy, THEN THE API SHALL return an HTTP 401 Unauthorized response.
8. IF user-supplied input contains patterns identified as SQL injection, XSS, or command injection attempts, THEN THE API SHALL reject the request with an HTTP 400 Bad Request response and log the attempt with the requesting user's ID and IP address.

---

### Requirement 23: Notification System

**User Story:** As a platform user, I want to receive timely notifications about events relevant to my role, so that I can take action without constantly checking the platform.

#### Acceptance Criteria

1. WHEN a Submission is accepted, rejected, or an issue report status is updated, THE Platform SHALL send a push notification to the affected Agent's mobile device containing the event type, form title or report title, and any relevant detail (rejection reason or resolution note).
2. WHEN a new Submission is received, an Agent account is created, or a data export is ready for download, THE Platform SHALL send an email notification to the relevant Org_Admin.
3. WHEN a notification cannot be delivered due to an invalid token or unreachable endpoint, THE Platform SHALL log the failure and retry delivery up to 3 times with a 5-minute interval between retries; after 3 failed attempts, THE Platform SHALL mark the notification as permanently failed and log the final failure.
4. THE Dashboard SHALL allow Org_Admins to configure which notification types they receive per channel (email, push); all notification types SHALL be enabled by default for all channels.
5. WHILE the Mobile_App is open in the foreground and the Agent receives one of the defined notification events (Submission accepted, Submission rejected, issue report status updated), THE Mobile_App SHALL display an in-app notification banner in addition to any push notification received while the app is in the background.
