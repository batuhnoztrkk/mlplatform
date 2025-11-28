from celery import Task
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer


class ProgressTask(Task):
    """
    Tüm ağır işlemler için ortak Celery task tabanı.
    Hem veritabanında tutulan model alanlarını güncelleyebilir,
    hem de WebSocket üzerinden ilgili proje kanalına progress mesajı gönderebilir.
    """

    def send_progress(self, project_id: int, percent: int, message: str, step: str | None = None):
        """
        Verilen proje için WebSocket kanalına progress bilgisi gönderir.
        """
        channel_layer = get_channel_layer()
        if not channel_layer:
            return

        payload = {
            "type": "progress.message",
            "event": "task_progress",
            "project_id": project_id,
            "percent": percent,
            "message": message,
        }
        if step:
            payload["step"] = step

        async_to_sync(channel_layer.group_send)(
            f"project_{project_id}",
            payload,
        )
