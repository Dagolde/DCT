import uuid
from django.db import models
from common.mixins import TimestampMixin


class FormTemplate(TimestampMixin):
    """
    Dynamic form definition. Full schema stored as JSONB.
    Example field in schema["fields"]:
      {"id":"f1","type":"text","label":"Full Name","required":true,"order":0}
    Supported types: text, long_text, number, date, select, multi_select, file, gps, photo
    """
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("published", "Published"),
        ("archived", "Archived"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE, related_name="forms"
    )
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, related_name="created_forms"
    )
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    schema = models.JSONField(default=dict)  # {"fields": [...]}
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    version = models.PositiveIntegerField(default=1)
    is_offline_enabled = models.BooleanField(default=True)

    class Meta:
        db_table = "forms_templates"
        indexes = [
            models.Index(fields=["organization", "status"]),
        ]

    def __str__(self):
        return f"{self.title} (v{self.version}) – {self.organization.name}"


class FormAssignment(TimestampMixin):
    """
    Optionally assigns a form to specific agents.
    If no assignment exists for a published form, it is visible to ALL agents in the tenant.
    """
    form = models.ForeignKey(FormTemplate, on_delete=models.CASCADE, related_name="assignments")
    agent = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="assigned_forms",
        limit_choices_to={"user_type": "agent"}
    )
    assigned_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, related_name="form_assignments_made"
    )
    due_date = models.DateField(null=True, blank=True)
    instructions = models.TextField(blank=True)

    class Meta:
        db_table = "forms_assignments"
        unique_together = ("form", "agent")

    def __str__(self):
        return f"{self.form.title} → {self.agent.full_name}"
