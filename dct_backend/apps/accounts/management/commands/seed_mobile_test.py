"""
Create a demo organization, agent, and published form for mobile app testing.

Usage:
  python manage.py seed_mobile_test
  python manage.py seed_mobile_test --slug demo --username agent1 --password agent123
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import AgentProfile, User
from apps.forms.models import FormTemplate
from apps.tenants.models import Organization


SAMPLE_SCHEMA = {
    "fields": [
        {"id": "respondent_name", "label": "Respondent name", "type": "text", "required": True},
        {"id": "age", "label": "Age", "type": "number", "required": False},
        {"id": "visit_date", "label": "Visit date", "type": "date", "required": True},
        {
            "id": "outcome",
            "label": "Outcome",
            "type": "select",
            "required": True,
            "options": ["Completed", "Partial", "Refused"],
        },
        {"id": "site_location", "label": "Site GPS", "type": "gps", "required": False},
        {"id": "notes", "label": "Notes", "type": "long_text", "required": False},
    ]
}


class Command(BaseCommand):
    help = "Seed org + agent + published form for mobile testing"

    def add_arguments(self, parser):
        parser.add_argument("--slug", default="demo", help="Organization slug")
        parser.add_argument("--name", default="Demo Organization", help="Organization display name")
        parser.add_argument("--email", default="demo@dct.local", help="Organization contact email")
        parser.add_argument("--username", default="agent1", help="Agent username (mobile login)")
        parser.add_argument("--password", default="agent123", help="Agent password")
        parser.add_argument("--form-title", default="Field Survey", dest="form_title")

    @transaction.atomic
    def handle(self, *args, **options):
        slug = options["slug"].strip().lower()
        username = options["username"].strip()
        password = options["password"]

        org, org_created = Organization.objects.get_or_create(
            slug=slug,
            defaults={
                "name": options["name"],
                "email": options["email"],
                "status": "active",
            },
        )
        if not org_created and org.status != "active":
            org.status = "active"
            org.save(update_fields=["status"])

        agent, agent_created = User.objects.get_or_create(
            username=username,
            organization=org,
            user_type="agent",
            defaults={
                "email": f"{username}@{slug}.local",
                "first_name": "Demo",
                "last_name": "Agent",
                "is_active": True,
                "is_email_verified": True,
            },
        )
        agent.set_password(password)
        agent.is_active = True
        agent.save()
        AgentProfile.objects.get_or_create(user=agent)

        admin_user = User.objects.filter(organization=org, user_type="org_admin").first()

        form, form_created = FormTemplate.objects.get_or_create(
            organization=org,
            title=options["form_title"],
            defaults={
                "description": "Sample form for mobile agent testing",
                "schema": SAMPLE_SCHEMA,
                "status": "published",
                "is_offline_enabled": True,
                "created_by": admin_user,
            },
        )
        if not form_created and form.status != "published":
            form.status = "published"
            form.schema = SAMPLE_SCHEMA
            form.save(update_fields=["status", "schema"])

        self.stdout.write(self.style.SUCCESS("Mobile test data ready:"))
        self.stdout.write(f"  Organization slug : {org.slug}")
        self.stdout.write(f"  Agent username      : {username}")
        self.stdout.write(f"  Agent password      : {password}")
        self.stdout.write(f"  Published form      : {form.title} ({form.id})")
        self.stdout.write("")
        self.stdout.write("In the DCT mobile app, sign in with org slug + username + password.")
        self.stdout.write("API URL (Android emulator): http://10.0.2.2:8000/api")
        self.stdout.write("API URL (physical device):  http://<your-pc-lan-ip>:8000/api")
