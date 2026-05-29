from django import forms
from django.contrib import admin
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.html import format_html

from apps.accounts.models import User

from .models import Organization
from .services import create_org_admin_user, get_org_admin


class OrganizationAdminForm(forms.ModelForm):
    """Extra fields for the first org admin (login) — not stored on Organization."""

    admin_email = forms.EmailField(
        label="Org admin email",
        required=False,
        help_text="Sign-in email for the organization dashboard.",
    )
    admin_password = forms.CharField(
        label="Org admin password",
        required=False,
        strip=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        help_text="Minimum 8 characters.",
    )
    admin_first_name = forms.CharField(label="Org admin first name", required=False, max_length=100)
    admin_last_name = forms.CharField(label="Org admin last name", required=False, max_length=100)

    class Meta:
        model = Organization
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        is_new = not (self.instance and self.instance.pk)
        admin = get_org_admin(self.instance) if not is_new else None

        if is_new:
            for name in ("admin_email", "admin_password", "admin_first_name", "admin_last_name"):
                self.fields[name].required = True
            self.fields["admin_password"].help_text = (
                "Minimum 8 characters. The org admin signs in with this email, password, "
                "and the organization slug (set above)."
            )
        elif admin:
            self.fields["admin_email"].initial = admin.email
            self.fields["admin_first_name"].initial = admin.first_name
            self.fields["admin_last_name"].initial = admin.last_name
            self.fields["admin_email"].disabled = True
            self.fields["admin_first_name"].disabled = True
            self.fields["admin_last_name"].disabled = True
            self.fields["admin_password"].help_text = (
                "Leave blank to keep the current password. "
                f"Login uses email, password, and org slug «{self.instance.slug}»."
            )
        else:
            for name in ("admin_email", "admin_password", "admin_first_name", "admin_last_name"):
                self.fields[name].required = True
            self.fields["admin_password"].help_text = (
                "This organization has no org admin yet. Set credentials so they can sign in."
            )

    def clean_admin_password(self):
        password = self.cleaned_data.get("admin_password") or ""
        if password:
            validate_password(password)
        return password

    def clean(self):
        cleaned = super().clean()
        is_new = not (self.instance and self.instance.pk)
        admin = get_org_admin(self.instance) if not is_new else None

        email = (cleaned.get("admin_email") or "").strip().lower()
        password = cleaned.get("admin_password") or ""
        first = (cleaned.get("admin_first_name") or "").strip()
        last = (cleaned.get("admin_last_name") or "").strip()

        if is_new or not admin:
            missing = []
            if not email:
                missing.append("org admin email")
            if not password:
                missing.append("org admin password")
            if not first:
                missing.append("org admin first name")
            if not last:
                missing.append("org admin last name")
            if missing:
                raise ValidationError(
                    "Required when creating an organization (or when no org admin exists): "
                    + ", ".join(missing)
                    + "."
                )
            if User.objects.filter(email=email).exists():
                raise ValidationError({"admin_email": "A user with this email already exists."})
        elif password and len(password) < 8:
            raise ValidationError({"admin_password": "Password must be at least 8 characters."})

        return cleaned


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    form = OrganizationAdminForm
    list_display = ("name", "slug", "email", "status", "org_admin_email", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "slug", "email")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("login_instructions",)

    fieldsets = (
        (None, {"fields": ("name", "slug", "email", "phone", "status")}),
        (
            "Organization admin login",
            {
                "description": (
                    "The org admin signs in at the API or dashboard with "
                    "<strong>email</strong>, <strong>password</strong>, and "
                    "<strong>organization slug</strong> (same as the slug field above)."
                ),
                "fields": (
                    "login_instructions",
                    "admin_email",
                    "admin_password",
                    "admin_first_name",
                    "admin_last_name",
                ),
            },
        ),
        (
            "Optional",
            {
                "classes": ("collapse",),
                "fields": (
                    "address",
                    "website",
                    "country",
                    "logo",
                    "data_retention_days",
                ),
            },
        ),
    )

    @admin.display(description="Org admin")
    def org_admin_email(self, obj: Organization) -> str:
        admin = get_org_admin(obj)
        return admin.email if admin else "—"

    @admin.display(description="How to sign in")
    def login_instructions(self, obj: Organization) -> str:
        if not obj or not obj.pk:
            return format_html(
                "<p>After saving, the org admin uses <code>POST /api/auth/login/</code> with "
                "<code>email</code>, <code>password</code>, and <code>org_slug</code> "
                "(the slug you set above).</p>"
            )
        admin = get_org_admin(obj)
        if admin:
            return format_html(
                "<p><strong>Org slug:</strong> <code>{}</code><br>"
                "<strong>Admin email:</strong> {}<br>"
                "Use email + password + org slug to sign in.</p>",
                obj.slug,
                admin.email,
            )
        return format_html(
            "<p><strong>No org admin yet.</strong> Fill in the fields below to create one.</p>"
        )

    def save_model(self, request, obj, form, change):
        admin_email = (form.cleaned_data.get("admin_email") or "").strip().lower()
        admin_password = form.cleaned_data.get("admin_password") or ""
        admin_first = (form.cleaned_data.get("admin_first_name") or "").strip()
        admin_last = (form.cleaned_data.get("admin_last_name") or "").strip()

        with transaction.atomic():
            super().save_model(request, obj, form, change)

            if not change:
                create_org_admin_user(
                    obj,
                    email=admin_email,
                    password=admin_password,
                    first_name=admin_first,
                    last_name=admin_last,
                )
                return

            admin = get_org_admin(obj)
            if admin and admin_password:
                admin.set_password(admin_password)
                admin.save(update_fields=["password"])
            elif not admin:
                create_org_admin_user(
                    obj,
                    email=admin_email,
                    password=admin_password,
                    first_name=admin_first,
                    last_name=admin_last,
                )
