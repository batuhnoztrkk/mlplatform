from channels.generic.websocket import AsyncWebsocketConsumer
import json


class ProjectProgressConsumer(AsyncWebsocketConsumer):
    """
    Her proje için `project_{id}` kanal grubuna bağlanan WebSocket consumer.
    Celery task'lerinden gelen progress mesajlarını frontend'e iletir.
    """

    async def connect(self):
        self.project_id = self.scope["url_route"]["kwargs"]["project_id"]
        self.group_name = f"project_{self.project_id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def progress_message(self, event):
        """
        ProgressTask.send_progress ile gönderilen event'leri aynen frontend'e iletir.
        """
        await self.send(text_data=json.dumps({
            "event": event.get("event"),
            "percent": event.get("percent"),
            "message": event.get("message"),
            "step": event.get("step"),
            "project_id": event.get("project_id"),
        }))
