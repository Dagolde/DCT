"""
WSGI config for DCT Data Collection Platform.

Exposes the WSGI callable as a module-level variable named ``application``.
Used by traditional WSGI servers (gunicorn, uWSGI) for non-WebSocket deployments.
For WebSocket support use config/asgi.py with Daphne or Uvicorn.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

application = get_wsgi_application()
