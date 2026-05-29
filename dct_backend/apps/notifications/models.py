import uuid
from django.db import models
from common.mixins import TimestampMixin


class Notification(TimestampMixin):
    TYPE_CHOICES = [
        ("submission_accepted", "Submission Accepted"),
        ("submission_rejected", "Submission Rejected"),
        ("new_form_assigned", "New Form Assigned"),
        ("agent_report", "Agent Report Submitted"),
        ("system", "System Notification"),
        ("billing", "Billing Alert"),
    ]
    CHANNEL_CHOICES = [
        ("push", "Push"),
        ("email", "Email"),
        ("in_app", "In-App"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("sent", "Sent"),
        ("failed", "Failed"),
        ("permanently_failed", "Permanently Failed"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES, default="in_app")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    retry_count = models.PositiveSmallIntegerField(default=0)
    last_attempted_at = models.DateTimeField(null=True, blank=True)
    related_submission = models.ForeignKey(
        "submissions.FormSubmission", on_delete=models.SET_NULL, null=True, blank=True
    )
    related_form = models.ForeignKey(
        "forms.FormTemplate", on_delete=models.SET_NULL, null=True, blank=True
    )
    metadata = models.JSONField(default=dict)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read"]),
        ]

    def __str__(self):
        return f"[{self.type}] → {self.recipient.email}"


class NotificationPreference(TimestampMixin):
    """Per-user, per-event-type notification channel preferences. All enabled by default."""
    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="notification_prefs"
    )
    event_type = models.CharField(max_length=50)
    email_enabled = models.BooleanField(default=True)
    push_enabled = models.BooleanField(default=True)

    class Meta:
        db_table = "notification_preferences"
        unique_together = ("user", "event_type")

    def __str__(self):
        return f"{self.user.email} – {self.event_type}"
