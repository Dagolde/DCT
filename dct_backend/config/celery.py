"""
Celery application entry point for DCT Data Collection Platform.

Usage:
    celery -A config worker -l info
    celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("dct")
app.config_from_object("django.conf:settings", namespace="CELERY")
# Explicitly include common.tasks so generate_ai_report and other shared tasks are registered
app.autodiscover_tasks(["common"])
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Utility task for verifying Celery connectivity."""
    print(f"Request: {self.request!r}")
