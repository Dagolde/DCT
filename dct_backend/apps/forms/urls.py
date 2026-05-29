from rest_framework.routers import DefaultRouter
from .views import FormTemplateViewSet, AgentFormViewSet

router = DefaultRouter()
router.register(r"admin/forms", FormTemplateViewSet, basename="admin-forms")
router.register(r"agent/forms", AgentFormViewSet, basename="agent-forms")

urlpatterns = router.urls
