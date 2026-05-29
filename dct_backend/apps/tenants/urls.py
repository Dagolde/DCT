from django.urls import path
from .views import OrgProfileView, NotificationPreferenceView, DataRetentionView

urlpatterns = [
    path("admin/profile/", OrgProfileView.as_view(), name="admin-profile"),
    path("admin/notification-preferences/", NotificationPreferenceView.as_view(), name="admin-notif-prefs"),
    path("admin/data-retention/", DataRetentionView.as_view(), name="admin-data-retention"),
]
