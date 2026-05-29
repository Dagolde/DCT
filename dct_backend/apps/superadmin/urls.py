from rest_framework.routers import DefaultRouter
from django.urls import path
from .views import (
    SuperAdminOrganizationViewSet, SuperAdminAnalyticsView,
    SuperAdminUserViewSet, SystemSettingsViewSet,
)

router = DefaultRouter()
router.register(r"super-admin/organizations", SuperAdminOrganizationViewSet, basename="sa-orgs")
router.register(r"super-admin/users", SuperAdminUserViewSet, basename="sa-users")
router.register(r"super-admin/settings", SystemSettingsViewSet, basename="sa-settings")

urlpatterns = router.urls + [
    path("super-admin/analytics/", SuperAdminAnalyticsView.as_view(), name="sa-analytics"),
]
