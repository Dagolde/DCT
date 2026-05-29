"""
ASGI config for DCT Data Collection Platform.

Exposes the ASGI callable as a module-level variable named ``application``.
Django Channels routes WebSocket connections under /ws/ to the appropriate
consumer; all other requests fall through to the standard Django ASGI handler.
"""

import os

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

# Initialize Django before importing app-level modules.
django_asgi_app = get_asgi_application()

from config.routing import websocket_urlpatterns  # noqa: E402 — must come after Django setup

application = ProtocolTypeRouter(
    {
        # Standard HTTP requests handled by Django.
        "http": django_asgi_app,
        # WebSocket connections routed through Channels.
        "websocket": AllowedHostsOriginValidator(
            AuthMiddlewareStack(
                URLRouter(websocket_urlpatterns)
            )
        ),
    }
)
