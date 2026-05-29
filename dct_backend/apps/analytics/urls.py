from django.urls import path
from .views import AdminAnalyticsView, PerFormAnalyticsView, PerAgentAnalyticsView, TimeSeriesAnalyticsView

urlpatterns = [
    path("admin/analytics/", AdminAnalyticsView.as_view(), name="admin-analytics"),
    path("admin/analytics/per-form/", PerFormAnalyticsView.as_view(), name="admin-analytics-per-form"),
    path("admin/analytics/per-agent/", PerAgentAnalyticsView.as_view(), name="admin-analytics-per-agent"),
    path("admin/analytics/time-series/", TimeSeriesAnalyticsView.as_view(), name="admin-analytics-time-series"),
]
