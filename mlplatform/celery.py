from __future__ import annotations

import os
from celery import Celery

# Django ayarlarını Celery için hazırla
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mlplatform.settings")

app = Celery("mlplatform")

# Celery ayarlarını Django settings içinden CELERY_ prefix'i ile al
app.config_from_object("django.conf:settings", namespace="CELERY")

# Tüm app'lerdeki tasks.py dosyalarını otomatik keşfet
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    """
    Basit bir test görevi. Geliştirme sırasında Celery'nin çalıştığını
    hızlıca doğrulamak için kullanılabilir.
    """
    print(f"Debug görevi çalıştı: {self.request!r}")
