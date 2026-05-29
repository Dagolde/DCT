from rest_framework import serializers

from apps.core.models import SuperAdminRole
from apps.core.super_admin_catalog import (
    SUPER_ADMIN_PERMISSION_KEY_SET,
    normalize_super_admin_permissions,
)


class SuperAdminRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = SuperAdminRole
        fields = ["id", "name", "permissions", "description", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_permissions(self, value):
        return normalize_super_admin_permissions(value)
