"""
WebSocket consumer for live analytics updates.

AnalyticsConsumer:
  - Connects authenticated Org Admins to the tenant-scoped channel group.
  - Receives analytics_update events from the submission sync view and
    forwards them to all connected clients in the group.

Full implementation is in Task 11.
"""

import json

from channels.generic.websocket import AsyncWebsocketConsumer


class AnalyticsConsumer(AsyncWebsocketConsumer):
    """Live analytics WebSocket consumer for Org Admin dashboards."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        tenant_id = getattr(getattr(user, "organization", None), "id", None)
        if not tenant_id:
            await self.close(code=4003)
            return

        self.group_name = f"analytics_{tenant_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        # Clients do not send messages to this consumer.
        pass

    async def analytics_update(self, event):
        """Handle analytics.update messages from the channel layer."""
        await self.send(text_data=json.dumps(event.get("data", {})))
