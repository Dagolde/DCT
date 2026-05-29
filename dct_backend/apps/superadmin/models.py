import uuid
from django.db import models
from common.mixins import TimestampMixin


class ImpersonationSession(TimestampMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    super_admin = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="+"
    )
    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE
    )
    token_jti = models.CharField(max_length=255, unique=True)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "superadmin_impersonation_sessions"

    def __str__(self):
        return f"Impersonation by {self.super_admin} on {self.organization}"
