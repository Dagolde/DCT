import uuid
from django.db import models
from common.mixins import TimestampMixin


class AgentReport(TimestampMixin):
    PRIORITY_CHOICES = [("low", "Low"), ("medium", "Medium"), ("high", "High")]
    STATUS_CHOICES = [("open", "Open"), ("in_progress", "In Progress"), ("resolved", "Resolved")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="agent_reports")
    organization = models.ForeignKey("tenants.Organization", on_delete=models.CASCADE, related_name="agent_reports")
    form = models.ForeignKey("forms.FormTemplate", on_delete=models.SET_NULL, null=True, blank=True)
    submission = models.ForeignKey("submissions.FormSubmission", on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=150)
    description = models.TextField(max_length=2000)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="medium")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")
    resolution_note = models.TextField(blank=True)
    resolved_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="resolved_reports")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "reports_agent_reports"

    def __str__(self):
        return f"[{self.priority}] {self.title}"


class AgentReportAttachment(TimestampMixin):
    report = models.ForeignKey(AgentReport, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="report_attachments/%Y/%m/")
    file_type = models.CharField(max_length=50, blank=True)
    file_size = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "reports_agent_report_attachments"


class AdminReport(TimestampMixin):
    REPORT_TYPE_CHOICES = [("summary", "Summary"), ("analytics", "Analytics"), ("custom", "Custom")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("tenants.Organization", on_delete=models.CASCADE, related_name="admin_reports")
    created_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    title = models.CharField(max_length=255)
    report_type = models.CharField(max_length=20, choices=REPORT_TYPE_CHOICES)
    filters = models.JSONField(default=dict)
    prompt_used = models.TextField(blank=True)
    content = models.TextField(blank=True)
    export_url = models.URLField(blank=True)
    is_generated = models.BooleanField(default=False)
    generated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "reports_admin_reports"

    def __str__(self):
        return f"{self.title} – {self.organization.name}"
