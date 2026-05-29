import uuid
from django.db import models
from common.mixins import TimestampMixin


class AuditLog(TimestampMixin):
    ACTION_CHOICES = [
        ("create", "Create"), ("update", "Update"), ("delete", "Delete"),
        ("login", "Login"), ("logout", "Logout"), ("export", "Export"), ("import", "Import"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, related_name="audit_logs")
    organization = models.ForeignKey("tenants.Organization", on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100, blank=True)
    changes = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} on {self.model_name} by {self.actor}"
