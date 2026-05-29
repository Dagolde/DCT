"""
WebSocket consumer for per-user push notifications.

NotificationConsumer:
  - Connects authenticated users to their personal notification channel.
  - Receives notification events and forwards them to the connected client.

Full implementation is in Task 18.
"""

import json

from channels.generic.websocket import AsyncWebsocketConsumer


class NotificationConsumer(AsyncWebsocketConsumer):
    """Per-user notification WebSocket consumer."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        # The URL captures user_id for routing; verify it matches the authenticated user.
        url_user_id = self.scope["url_route"]["kwargs"].get("user_id")
        if str(user.id) != str(url_user_id):
            await self.close(code=4003)
            return

        self.group_name = f"notifications_{user.id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        # Clients do not send messages to this consumer.
        pass

    async def notification_message(self, event):
        """Handle notification.message events from the channel layer."""
        await self.send(text_data=json.dumps(event.get("data", {})))
