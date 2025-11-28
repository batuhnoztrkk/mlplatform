FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Sistem bağımlılıkları
RUN apt-get update && \
    apt-get install -y build-essential libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Python bağımlılıkları
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Proje dosyaları
COPY . .

# Entrypoint izinleri
RUN chmod +x scripts/entrypoint.sh
RUN chmod -R 777 /app

# Watchmedo için watchdog gerekli (pip ile yüklenmiş olmalı)
# requirements.txt içine mutlaka:
# watchdog
# eklenmiş olmalı.

EXPOSE 8317

# Varsayılan start mekanizması
ENTRYPOINT ["scripts/entrypoint.sh"]

# Default komut → gunicorn + uvicorn worker + watchmedo
CMD ["chill"]
