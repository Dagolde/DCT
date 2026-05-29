from django.db.models import Count
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsOrgAdmin, IsSuperAdmin
from .feature_catalog import (
    PLAN_FEATURE_KEY_SET,
    feature_catalog_response,
    normalize_feature_flags,
)
from .models import BillingChangeLog, BillingPlan, OrganizationSubscription, PaymentTransaction


class BillingPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = BillingPlan
        fields = [
            "id", "name", "price", "currency", "interval",
            "max_agents", "max_forms", "max_submissions",
            "features", "is_active", "stripe_price_id",
        ]

    def validate_features(self, value):
        return normalize_feature_flags(value, PLAN_FEATURE_KEY_SET)


class OrganizationSubscriptionSerializer(serializers.ModelSerializer):
    plan = BillingPlanSerializer(read_only=True)
    plan_id = serializers.IntegerField(write_only=True, required=False)
    organization_name = serializers.CharField(source="organization.name", read_only=True)

    class Meta:
        model = OrganizationSubscription
        fields = [
            "id", "organization", "organization_name", "plan", "plan_id",
            "status", "start_date", "end_date", "auto_renew", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def update(self, instance, validated_data):
        plan_id = validated_data.pop("plan_id", None)
        if plan_id is not None:
            instance.plan = BillingPlan.objects.get(pk=plan_id)
        return super().update(instance, validated_data)

    def create(self, validated_data):
        plan_id = validated_data.pop("plan_id", None)
        if plan_id is not None:
            validated_data["plan"] = BillingPlan.objects.get(pk=plan_id)
        return super().create(validated_data)


class BillingPlanViewSet(viewsets.ModelViewSet):
    """Super Admin: CRUD billing plans."""
    serializer_class = BillingPlanSerializer
    permission_classes = [IsSuperAdmin]
    queryset = BillingPlan.objects.all().order_by("price")


class OrganizationSubscriptionViewSet(viewsets.ModelViewSet):
    """Super Admin: manage org subscriptions."""
    serializer_class = OrganizationSubscriptionSerializer
    permission_classes = [IsSuperAdmin]
    queryset = OrganizationSubscription.objects.select_related("organization", "plan").all()

    def perform_update(self, serializer):
        instance = self.get_object()
        old_plan = instance.plan
        updated = serializer.save()
        if "plan_id" in self.request.data:
            BillingChangeLog.objects.create(
                super_admin=self.request.user,
                organization=updated.organization,
                old_plan=old_plan,
                new_plan=updated.plan,
            )


class FeatureCatalogView(APIView):
    """GET /api/billing/feature-catalog/ — plan features, org role keys, super-admin role keys."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = feature_catalog_response()
        user = request.user
        if user.is_authenticated and user.user_type in ("super_admin", "sub_super_admin"):
            from apps.core.super_admin_catalog import super_admin_permission_catalog_response

            data.update(super_admin_permission_catalog_response())
        return Response(data)


class PaymentTransactionSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_slug = serializers.CharField(source="organization.slug", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    initiated_by_email = serializers.CharField(source="initiated_by.email", read_only=True, default=None)

    class Meta:
        model = PaymentTransaction
        fields = [
            "id", "reference", "organization", "organization_name", "organization_slug",
            "plan", "plan_name", "amount", "currency", "status",
            "initiated_by_email", "failure_message", "completed_at", "created_at",
        ]


class SuperAdminPaymentTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    """Super Admin: all payment attempts (pending, success, failed, cancelled)."""
    serializer_class = PaymentTransactionSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        qs = PaymentTransaction.objects.select_related(
            "organization", "plan", "initiated_by"
        ).order_by("-created_at")
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        org_id = self.request.query_params.get("organization")
        if org_id:
            qs = qs.filter(organization_id=org_id)
        return qs

    @action(detail=False, methods=["get"])
    def summary(self, request):
        rows = PaymentTransaction.objects.values("status").annotate(count=Count("id"))
        data = {row["status"]: row["count"] for row in rows}
        for key in ("pending", "success", "cancelled", "failed"):
            data.setdefault(key, 0)
        return Response(data)


class OrgBillingPlansView(APIView):
    """GET /api/billing/plans/ — active plans for org admins (subscribe UI)."""
    permission_classes = [IsOrgAdmin]

    def get(self, request):
        plans = BillingPlan.objects.filter(is_active=True).order_by("price")
        return Response(BillingPlanSerializer(plans, many=True).data)
