"""Public (unauthenticated) endpoints for marketing / landing."""

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .feature_catalog import PLAN_FEATURE_KEYS, feature_catalog_response
from .models import BillingPlan
from .views import BillingPlanSerializer


class PublicLandingView(APIView):
    """
    GET /api/public/landing/
    Platform overview and active billing plans for the marketing site.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        plans = BillingPlan.objects.filter(is_active=True).order_by("price")
        catalog = feature_catalog_response()
        feature_labels = {k: label for k, label in PLAN_FEATURE_KEYS}

        plan_payload = []
        for p in BillingPlanSerializer(plans, many=True).data:
            enabled = [feature_labels[k] for k, on in (p.get("features") or {}).items() if on and k in feature_labels]
            plan_payload.append({**p, "feature_labels": enabled})

        return Response({
            "platform": {
                "name": "DCT",
                "full_name": "Data Collection Tool",
                "tagline": "Multi-tenant field data collection for teams that work in the real world.",
                "description": (
                    "DCT helps organizations build mobile-ready forms, deploy field agents, "
                    "collect structured submissions, and turn data into reports and analytics — "
                    "all in one secure, organization-scoped workspace."
                ),
                "highlights": [
                    {"title": "Mobile-first agents", "description": "Flutter app for offline-capable field data capture."},
                    {"title": "Custom forms", "description": "Design templates with validation and assign them to agents."},
                    {"title": "Real-time visibility", "description": "Dashboards, analytics, and exports for decision-makers."},
                    {"title": "Role-based access", "description": "Org admins control who sees forms, data, and settings."},
                    {"title": "Flexible billing", "description": "Choose a plan with the features and limits your team needs."},
                    {"title": "Secure & multi-tenant", "description": "Each organization is isolated with its own users and data."},
                ],
            },
            "plans": plan_payload,
            "plan_features": catalog["plan_features"],
        })
