"""
Tenants views — org profile, notification preferences, data retention.
Tasks: 15.1, 15.2, 15.3
"""
import os

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsOrgAdmin, IsOrgAdminOrUser
from .models import Organization


class OrgProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ["id", "name", "slug", "email", "phone", "address",
                  "logo", "website", "country", "status", "data_retention_days"]
        read_only_fields = ["id", "status"]


class OrgProfileView(APIView):
    """GET/PATCH /api/admin/profile/ — org profile management (Task 15.1)."""
    permission_classes = [IsOrgAdmin]

    def get(self, request):
        return Response(OrgProfileSerializer(request.user.organization).data)

    def patch(self, request):
        org = request.user.organization
        errors = {}
        data = request.data

        for field in ("name", "email", "phone", "address", "website", "country"):
            if field in data:
                setattr(org, field, data[field])

        if "logo" in request.FILES:
            logo = request.FILES["logo"]
            if logo.size > 2 * 1024 * 1024:
                errors["logo"] = ["Logo must not exceed 2 MB."]
            else:
                ext = os.path.splitext(logo.name)[1].lower()
                if ext not in (".jpg", ".jpeg", ".png", ".svg"):
                    errors["logo"] = ["Logo must be JPEG, PNG, or SVG."]
                else:
                    org.logo = logo

        if "slug" in data:
            new_slug = data["slug"].strip().lower()
            if new_slug != org.slug:
                if Organization.objects.filter(slug=new_slug).exclude(id=org.id).exists():
                    errors["slug"] = [f"The slug '{new_slug}' is already taken."]
                else:
                    org.slug = new_slug

        if errors:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "fields": errors}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        org.save()
        return Response(OrgProfileSerializer(org).data)


class NotificationPreferenceView(APIView):
    """GET/PATCH /api/admin/notification-preferences/ (Task 15.2)."""
    permission_classes = [IsOrgAdminOrUser]

    def _serializer_class(self):
        from apps.notifications.serializers import NotificationPreferenceSerializer
        return NotificationPreferenceSerializer

    def get(self, request):
        from apps.notifications.models import NotificationPreference
        prefs = NotificationPreference.objects.filter(user=request.user)
        return Response(self._serializer_class()(prefs, many=True).data)

    def patch(self, request):
        from apps.notifications.models import NotificationPreference
        for item in request.data.get("preferences", []):
            event_type = item.get("event_type")
            if not event_type:
                continue
            pref, _ = NotificationPreference.objects.get_or_create(
                user=request.user, event_type=event_type
            )
            if "email_enabled" in item:
                pref.email_enabled = bool(item["email_enabled"])
            if "push_enabled" in item:
                pref.push_enabled = bool(item["push_enabled"])
            pref.save()
        prefs = NotificationPreference.objects.filter(user=request.user)
        return Response(self._serializer_class()(prefs, many=True).data)


class DataRetentionView(APIView):
    """PATCH /api/admin/data-retention/ — set data retention policy (Task 15.3)."""
    permission_classes = [IsOrgAdmin]

    def patch(self, request):
        from django.core.cache import cache
        org = request.user.organization
        days = request.data.get("data_retention_days")
        if days is None:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "data_retention_days is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            days = int(days)
        except (TypeError, ValueError):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "data_retention_days must be an integer."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if days < 1 or days > 3650:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "data_retention_days must be between 1 and 3650."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        org.data_retention_days = days
        org.save(update_fields=["data_retention_days"])
        # Immediately invalidate analytics cache so archived submissions are excluded
        cache.delete(f"analytics_summary_{org.id}")
        return Response({"detail": f"Data retention policy set to {days} days.", "data_retention_days": days})
