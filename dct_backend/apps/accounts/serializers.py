from rest_framework import serializers
from .models import User, AdminRole, UserRole, AgentProfile


class UserSerializer(serializers.ModelSerializer):
    role_name = serializers.SerializerMethodField()
    role_id = serializers.SerializerMethodField()
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "first_name", "last_name",
            "phone", "avatar", "user_type", "is_active",
            "role_name", "role_id", "full_name", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_role_name(self, obj):
        try:
            return obj.role_assignment.role.name
        except Exception:
            return None

    def get_role_id(self, obj):
        try:
            return obj.role_assignment.role_id
        except Exception:
            return None


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            "email", "username", "password",
            "first_name", "last_name", "phone",
            "user_type", "role_id",
        ]

    def validate_username(self, value):
        if len(value) < 3 or len(value) > 50:
            raise serializers.ValidationError("Username must be 3–50 characters.")
        org = self.context.get("organization")
        if org and User.objects.filter(username=value, organization=org).exists():
            raise serializers.ValidationError("This username is already taken in your organization.")
        return value

    def validate_first_name(self, value):
        if not value or len(value) > 100:
            raise serializers.ValidationError("Full name must be 1–100 characters.")
        return value

    def create(self, validated_data):
        role_id = validated_data.pop("role_id", None)
        password = validated_data.pop("password")
        org = self.context.get("organization")
        user_type = self.context.get("user_type") or validated_data.get("user_type", "org_user")
        validated_data["user_type"] = user_type
        user = User.objects.create_user(password=password, organization=org, **validated_data)
        if role_id:
            try:
                role = AdminRole.objects.get(id=role_id, organization=org)
                UserRole.objects.create(user=user, role=role)
            except AdminRole.DoesNotExist:
                pass
        if user.user_type == "agent":
            AgentProfile.objects.get_or_create(user=user)
        # Send credentials email
        try:
            from common.tasks import send_email_notification
            send_email_notification.delay(
                str(user.id),
                "Your DCT account credentials",
                "agent_credentials",
                {"username": user.username, "org_name": org.name if org else ""},
            )
        except Exception:
            pass
        return user


class AdminRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdminRole
        fields = ["id", "name", "permissions", "description", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_permissions(self, value):
        from apps.billing.feature_catalog import ROLE_PERMISSION_KEY_SET, normalize_feature_flags
        from apps.billing.services import org_plan_features

        perms = normalize_feature_flags(value, ROLE_PERMISSION_KEY_SET)
        org = self.context.get("organization")
        if org:
            plan_features = org_plan_features(org)
            for key, enabled in perms.items():
                if enabled and not plan_features.get(key):
                    raise serializers.ValidationError(
                        f"Permission '{key}' is not included in your organization's plan."
                    )
        return perms


class OrgUserUpdateSerializer(serializers.ModelSerializer):
    role_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone", "role_id"]

    def validate_role_id(self, value):
        if value is None:
            return value
        org = self.context.get("organization")
        if not AdminRole.objects.filter(id=value, organization=org).exists():
            raise serializers.ValidationError("Role not found in this organization.")
        return value

    def update(self, instance, validated_data):
        role_id = validated_data.pop("role_id", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()

        if "role_id" in self.initial_data:
            org = self.context.get("organization")
            UserRole.objects.filter(user=instance).delete()
            if role_id is not None:
                role = AdminRole.objects.get(id=role_id, organization=org)
                UserRole.objects.create(user=instance, role=role)
        return instance


class AgentProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = AgentProfile
        fields = [
            "id", "user", "employee_id", "department",
            "assigned_region", "last_sync_at", "is_online",
        ]
