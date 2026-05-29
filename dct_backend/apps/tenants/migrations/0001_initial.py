import uuid
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models
import common.validators


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Organization",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=255)),
                (
                    "slug",
                    models.SlugField(
                        help_text="URL-safe identifier used in agent login and API routing (3–100 chars).",
                        max_length=100,
                        unique=True,
                        validators=[common.validators.validate_slug],
                    ),
                ),
                (
                    "email",
                    models.EmailField(
                        help_text="Primary contact / owner email for the organization.",
                        max_length=254,
                        unique=True,
                    ),
                ),
                ("phone", models.CharField(blank=True, max_length=30)),
                ("address", models.TextField(blank=True)),
                ("website", models.URLField(blank=True)),
                ("country", models.CharField(blank=True, max_length=100)),
                (
                    "logo",
                    models.ImageField(
                        blank=True,
                        help_text="Organization logo. Accepted formats: JPEG, PNG, SVG. Max 2 MB.",
                        null=True,
                        upload_to="org_logos/",
                        validators=[common.validators.validate_image_extension],
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("active", "Active"),
                            ("suspended", "Suspended"),
                            ("deleted", "Deleted"),
                        ],
                        db_index=True,
                        default="active",
                        max_length=20,
                    ),
                ),
                (
                    "data_retention_days",
                    models.PositiveIntegerField(
                        blank=True,
                        help_text="Number of days to retain submissions before archival (1–3650). Leave blank to retain indefinitely.",
                        null=True,
                        validators=[
                            django.core.validators.MinValueValidator(
                                1, message="Data retention must be at least 1 day."
                            ),
                            django.core.validators.MaxValueValidator(
                                3650,
                                message="Data retention must not exceed 3650 days (10 years).",
                            ),
                        ],
                    ),
                ),
            ],
            options={
                "verbose_name": "Organization",
                "verbose_name_plural": "Organizations",
                "db_table": "tenants_organizations",
                "ordering": ["name"],
            },
        ),
        migrations.AddIndex(
            model_name="organization",
            index=models.Index(fields=["slug"], name="tenants_org_slug_idx"),
        ),
        migrations.AddIndex(
            model_name="organization",
            index=models.Index(fields=["status"], name="tenants_org_status_idx"),
        ),
    ]
