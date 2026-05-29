from django.db import models
from common.mixins import TimestampMixin


class SystemSettings(TimestampMixin):
    key = models.CharField(max_length=100, unique=True)
    value = models.TextField()
    description = models.TextField(blank=True)

    class Meta:
        db_table = "core_system_settings"

    def __str__(self):
        return self.key


class SuperAdminRole(TimestampMixin):
    name = models.CharField(max_length=100, unique=True)
    permissions = models.JSONField(default=dict)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "core_super_admin_roles"

    def __str__(self):
        return self.name
