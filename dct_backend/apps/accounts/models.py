import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from common.mixins import TimestampMixin


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("user_type", "super_admin")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, TimestampMixin):
    USER_TYPE_CHOICES = [
        ("super_admin", "Super Admin"),
        ("sub_super_admin", "Sub Super Admin"),
        ("org_admin", "Org Admin"),
        ("org_user", "Org User"),
        ("agent", "Agent"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=150, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)
    user_type = models.CharField(max_length=20, choices=USER_TYPE_CHOICES, default="org_user")
    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE,
        null=True, blank=True, related_name="users"
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    super_admin_role = models.ForeignKey(
        "core.SuperAdminRole", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="users"
    )
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username", "first_name", "last_name"]
    objects = UserManager()

    class Meta:
        db_table = "accounts_users"

    def __str__(self):
        return f"{self.email} ({self.user_type})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class AdminRole(TimestampMixin):
    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE, related_name="roles"
    )
    name = models.CharField(max_length=100)
    permissions = models.JSONField(default=dict)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "accounts_admin_roles"
        unique_together = ("organization", "name")

    def __str__(self):
        return f"{self.organization.name} – {self.name}"


class UserRole(TimestampMixin):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="role_assignment")
    role = models.ForeignKey(AdminRole, on_delete=models.CASCADE, related_name="assignments")

    class Meta:
        db_table = "accounts_user_roles"

    def __str__(self):
        return f"{self.user.email} → {self.role.name}"


class RoleChangeAuditLog(TimestampMixin):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    target_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    tenant = models.ForeignKey("tenants.Organization", on_delete=models.CASCADE)
    roles_before = models.JSONField()
    roles_after = models.JSONField()

    class Meta:
        db_table = "accounts_role_change_audit"


class AgentProfile(TimestampMixin):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="agent_profile")
    employee_id = models.CharField(max_length=100, blank=True)
    department = models.CharField(max_length=150, blank=True)
    assigned_region = models.CharField(max_length=255, blank=True)
    device_token = models.TextField(blank=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)
    is_online = models.BooleanField(default=False)

    class Meta:
        db_table = "accounts_agent_profiles"

    def __str__(self):
        return f"Agent: {self.user.full_name}"
