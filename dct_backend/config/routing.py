"""
WebSocket URL routing for Django Channels.

Paths:
  /ws/admin/analytics/          — live analytics updates for Org Admins
  /ws/notifications/<user_id>/  — per-user push notification stream
"""

from django.urls import re_path

# These consumers are implemented in Task 11 (analytics) and Task 18 (notifications).
# Stubs are imported here so the ASGI application can start without errors.
from apps.analytics.consumers import AnalyticsConsumer
from apps.notifications.consumers import NotificationConsumer

websocket_urlpatterns = [
    re_path(r"^ws/admin/analytics/$", AnalyticsConsumer.as_asgi()),
    re_path(r"^ws/notifications/(?P<user_id>[0-9a-f-]+)/$", NotificationConsumer.as_asgi()),
]
