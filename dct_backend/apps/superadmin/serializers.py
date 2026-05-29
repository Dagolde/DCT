from datetime import date

from rest_framework import serializers

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.billing.models import BillingPlan, Invoice, OrganizationSubscription
from apps.tenants.models import Organization
from apps.tenants.services import create_organization_with_admin, get_org_admin


class OrgAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "is_active"]


class OrgSubscriptionBriefSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    plan_id = serializers.IntegerField(source="plan.id", read_only=True)

    class Meta:
        model = OrganizationSubscription
        fields = ["id", "plan_id", "plan_name", "status", "start_date", "end_date", "auto_renew"]


class OrgListSerializer(serializers.ModelSerializer):
    agent_count = serializers.SerializerMethodField()
    org_admin_email = serializers.SerializerMethodField()
    subscription_status = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id", "name", "slug", "email", "phone", "status",
            "agent_count", "org_admin_email", "subscription_status", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_agent_count(self, obj):
        return obj.users.filter(user_type="agent", is_active=True).count()

    def get_org_admin_email(self, obj):
        admin = get_org_admin(obj)
        return admin.email if admin else None

    def get_subscription_status(self, obj):
        try:
            return obj.subscription.status
        except OrganizationSubscription.DoesNotExist:
            return None


class OrgDetailSerializer(serializers.ModelSerializer):
    org_admin = serializers.SerializerMethodField()
    subscription = serializers.SerializerMethodField()
    agent_count = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id", "name", "slug", "email", "phone", "address", "website", "country",
            "status", "data_retention_days", "created_at", "updated_at",
            "org_admin", "subscription", "agent_count",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_org_admin(self, obj):
        admin = get_org_admin(obj)
        return OrgAdminSerializer(admin).data if admin else None

    def get_subscription(self, obj):
        try:
            return OrgSubscriptionBriefSerializer(obj.subscription).data
        except OrganizationSubscription.DoesNotExist:
            return None

    def get_agent_count(self, obj):
        return obj.users.filter(user_type="agent", is_active=True).count()


class OrgCreateSerializer(serializers.ModelSerializer):
    admin_email = serializers.EmailField(write_only=True)
    admin_password = serializers.CharField(write_only=True, min_length=8)
    admin_first_name = serializers.CharField(write_only=True)
    admin_last_name = serializers.CharField(write_only=True)

    class Meta:
        model = Organization
        fields = [
            "name", "slug", "email", "phone", "address", "website", "country",
            "data_retention_days",
            "admin_email", "admin_password", "admin_first_name", "admin_last_name",
        ]

    def create(self, validated_data):
        admin_data = {
            "email": validated_data.pop("admin_email"),
            "password": validated_data.pop("admin_password"),
            "first_name": validated_data.pop("admin_first_name"),
            "last_name": validated_data.pop("admin_last_name"),
        }
        org_data = validated_data
        return create_organization_with_admin(org_data, admin_data)


class OrgAdminPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(min_length=8, write_only=True)


class SubAdminCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    super_admin_role_id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = User
        fields = [
            "email", "username", "password", "first_name", "last_name",
            "super_admin_role_id",
        ]

    def validate_email(self, value):
        if User.objects.filter(email=value.strip().lower()).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.strip().lower()

    def create(self, validated_data):
        password = validated_data.pop("password")
        role_id = validated_data.pop("super_admin_role_id", None)
        email = validated_data["email"]
        validated_data.setdefault("username", email)
        validated_data["user_type"] = "sub_super_admin"
        user = User.objects.create_user(password=password, **validated_data)
        if role_id:
            user.super_admin_role_id = role_id
            user.save(update_fields=["super_admin_role_id"])
        return user


class SuperAdminUserSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source="super_admin_role.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "first_name", "last_name",
            "user_type", "is_active", "role_name", "created_at",
        ]
        read_only_fields = ["id", "created_at", "user_type"]


class PlatformUserSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)
    organization_slug = serializers.CharField(source="organization.slug", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "first_name", "last_name",
            "user_type", "is_active", "organization_name", "organization_slug", "created_at",
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "organization", "organization_name", "plan_name",
            "amount", "currency", "status", "paid_at",
            "period_start", "period_end", "created_at",
        ]


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default=None)
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = [
            "id", "actor_email", "organization_name", "action", "model_name",
            "object_id", "ip_address", "created_at",
        ]


class AssignSubscriptionSerializer(serializers.Serializer):
    organization_id = serializers.UUIDField()
    plan_id = serializers.IntegerField()
    status = serializers.ChoiceField(
        choices=["active", "trialing", "past_due", "cancelled"],
        default="active",
    )
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False, allow_null=True)
    auto_renew = serializers.BooleanField(default=True)

    def save(self, super_admin):
        from apps.billing.models import BillingChangeLog

        org_id = self.validated_data["organization_id"]
        plan = BillingPlan.objects.get(pk=self.validated_data["plan_id"])
        org = Organization.objects.get(pk=org_id)
        start = self.validated_data.get("start_date") or date.today()

        old_plan = None
        try:
            sub = org.subscription
            old_plan = sub.plan
            sub.plan = plan
            sub.status = self.validated_data["status"]
            sub.start_date = start
            sub.end_date = self.validated_data.get("end_date")
            sub.auto_renew = self.validated_data.get("auto_renew", True)
            sub.save()
        except OrganizationSubscription.DoesNotExist:
            sub = OrganizationSubscription.objects.create(
                organization=org,
                plan=plan,
                status=self.validated_data["status"],
                start_date=start,
                end_date=self.validated_data.get("end_date"),
                auto_renew=self.validated_data.get("auto_renew", True),
            )

        BillingChangeLog.objects.create(
            super_admin=super_admin,
            organization=org,
            old_plan=old_plan,
            new_plan=plan,
        )
        return sub
