import uuid
from django.db import models
from common.mixins import TimestampMixin


class DataExport(TimestampMixin):
    FORMAT_CHOICES = [("csv", "CSV"), ("xlsx", "Excel"), ("json", "JSON")]
    STATUS_CHOICES = [
        ("pending", "Pending"), ("processing", "Processing"),
        ("ready", "Ready"), ("failed", "Failed"), ("expired", "Expired"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("tenants.Organization", on_delete=models.CASCADE, related_name="exports")
    requested_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    form = models.ForeignKey("forms.FormTemplate", on_delete=models.SET_NULL, null=True, blank=True)
    filters = models.JSONField(default=dict)
    format = models.CharField(max_length=10, choices=FORMAT_CHOICES, default="xlsx")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    file_url = models.URLField(blank=True)
    row_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "data_exports"

    def __str__(self):
        return f"Export {self.format.upper()} [{self.status}]"


class ImportJob(TimestampMixin):
    STATUS_CHOICES = [
        ("pending", "Pending"), ("processing", "Processing"),
        ("complete", "Complete"), ("failed", "Failed"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("tenants.Organization", on_delete=models.CASCADE, related_name="imports")
    requested_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    form = models.ForeignKey("forms.FormTemplate", on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    rows_processed = models.PositiveIntegerField(default=0)
    rows_imported = models.PositiveIntegerField(default=0)
    error_summary = models.JSONField(default=list)

    class Meta:
        db_table = "data_imports"

    def __str__(self):
        return f"Import [{self.status}]"
