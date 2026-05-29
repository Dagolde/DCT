import uuid
from django.db import models
from common.mixins import TimestampMixin


class FormSubmission(TimestampMixin):
    """
    Single submitted form instance. UUID is client-generated for deduplication.
    Status flow: draft → synced (pending review) → accepted | rejected → synced (on resubmit)
    """
    STATUS_CHOICES = [
        ("draft", "Draft"),       # saved locally, not yet synced
        ("synced", "Synced"),     # on server, pending review
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
    ]
    id = models.UUIDField(primary_key=True, editable=False)  # client-generated
    form = models.ForeignKey(
        "forms.FormTemplate", on_delete=models.PROTECT, related_name="submissions"
    )
    agent = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="submissions",
        limit_choices_to={"user_type": "agent"}
    )
    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE, related_name="submissions"
    )
    data = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    synced_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    local_id = models.CharField(max_length=100, blank=True)
    form_version = models.PositiveIntegerField(default=1)
    is_archived = models.BooleanField(default=False)

    class Meta:
        db_table = "submissions_form_submissions"
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "form"]),
            models.Index(fields=["organization", "agent"]),
            models.Index(fields=["organization", "submitted_at"]),
        ]

    def __str__(self):
        return f"{self.form.title} by {self.agent.full_name} [{self.status}]"


class SubmissionReview(TimestampMixin):
    """Full audit trail — one record per accept/reject action."""
    ACTION_CHOICES = [("accepted", "Accepted"), ("rejected", "Rejected")]
    submission = models.ForeignKey(
        FormSubmission, on_delete=models.CASCADE, related_name="reviews"
    )
    reviewed_by = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="reviews_made"
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    comment = models.TextField(blank=True)
    flagged_fields = models.JSONField(default=list)

    class Meta:
        db_table = "submissions_reviews"

    def __str__(self):
        return f"{self.submission.id} – {self.action} by {self.reviewed_by.email}"


class SubmissionAttachment(TimestampMixin):
    """Files/photos attached to a submission, linked to a specific field."""
    submission = models.ForeignKey(
        FormSubmission, on_delete=models.CASCADE, related_name="attachments"
    )
    field_id = models.CharField(max_length=50)
    file = models.FileField(upload_to="submission_files/%Y/%m/")
    file_type = models.CharField(max_length=50, blank=True)
    file_size = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True
    )

    class Meta:
        db_table = "submissions_attachments"

    def __str__(self):
        return f"Attachment for {self.submission.id} – field {self.field_id}"
