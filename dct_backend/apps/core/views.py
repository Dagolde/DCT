from rest_framework import viewsets
from rest_framework.response import Response
from common.permissions import IsSuperAdmin
from .models import SystemSettings, SuperAdminRole
from rest_framework import serializers


class SystemSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemSettings
        fields = ["id", "key", "value", "description", "updated_at"]
        read_only_fields = ["id", "updated_at"]


class SuperAdminRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = SuperAdminRole
        fields = ["id", "name", "permissions", "description", "created_at"]
        read_only_fields = ["id", "created_at"]


class SystemSettingsViewSet(viewsets.ModelViewSet):
    """Super Admin: retrieve and patch system settings."""
    serializer_class = SystemSettingsSerializer
    permission_classes = [IsSuperAdmin]
    queryset = SystemSettings.objects.all()


class SuperAdminRoleViewSet(viewsets.ModelViewSet):
    """Super Admin: manage super-admin roles."""
    serializer_class = SuperAdminRoleSerializer
    permission_classes = [IsSuperAdmin]
    queryset = SuperAdminRole.objects.all()
