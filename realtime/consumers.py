from channels.generic.websocket import AsyncJsonWebsocketConsumer


class ProjectProgressConsumer(AsyncJsonWebsocketConsumer):
    """
    Proje bazlı progress ve anlık mesajları ileten websocket consumer.
    Celery görevleri buraya mesaj göndererek frontend'deki progress bar'ı
    ve toast mesajlarını güncelleyecek.
    """

    async def connect(self):
        self.project_id = self.scope["url_route"]["kwargs"]["project_id"]
        self.group_name = f"project_{self.project_id}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        """
        Gerekirse client'tan gelen test mesajlarını işlemek için kullanılabilir.
        Şimdilik boş bırakıyoruz.
        """
        pass

    async def progress_message(self, event):
        """
        Celery görevlerinden gelen progress mesajlarını client'a iletir.
        """
        await self.send_json(event.get("data", {}))
