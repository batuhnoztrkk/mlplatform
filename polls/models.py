from django.db import models
from django.utils import timezone

from projects.models import Project
from datasets.models import DatasetVersion
from ml_experiments.models import ModelRun


class FieldType(models.TextChoices):
    NUMBER = "NUMBER", "Sayısal"
    SELECT = "SELECT", "Seçim (SelectBox)"
    TEXT = "TEXT", "Metin (TextBox)"


class NumberSubtype(models.TextChoices):
    INT = "INT", "Tam sayı"
    FLOAT = "FLOAT", "Ondalık (float)"


class PollConfig(models.Model):
    """
    Bir proje için oluşturulan anketin ana ayarları.
    Şimdilik her proje için tek aktif anket varsayıyoruz.
    """

    project = models.OneToOneField(
        Project,
        on_delete=models.CASCADE,
        related_name="poll_config",
        verbose_name="Proje",
    )
    dataset_version = models.ForeignKey(
        DatasetVersion,
        on_delete=models.PROTECT,
        related_name="polls",
        verbose_name="Veri Seti Versiyonu",
    )
    model_run = models.ForeignKey(
        ModelRun,
        on_delete=models.PROTECT,
        related_name="polls",
        verbose_name="Kullanılacak Model Koşusu",
    )

    title = models.CharField(max_length=255, verbose_name="Anket Başlığı")
    description = models.TextField(blank=True, verbose_name="Anket Açıklaması")

    is_active = models.BooleanField(default=True, verbose_name="Aktif mi?")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    public_slug = models.CharField(
        max_length=32,
        unique=True,
        help_text="Dış link için kullanılacak kısa anahtar. Proje slug'ı ile birlikte kullanılır.",
    )

    qr_code = models.ImageField(
        upload_to="polls/qr/",
        blank=True,
        null=True,
        verbose_name="Anket QR Kodu"
    )

    class Meta:
        verbose_name = "Anket Yapılandırması"
        verbose_name_plural = "Anket Yapılandırmaları"

    def __str__(self):
        return f"{self.project.name} - Anket"


class PollQuestion(models.Model):
    """
    Anket üzerinde sorulacak tek bir soru / alan.
    Dataset'teki bir sütuna karşılık gelir.
    """

    poll = models.ForeignKey(
        PollConfig,
        on_delete=models.CASCADE,
        related_name="questions",
        verbose_name="Anket",
    )
    column_name = models.CharField(
        max_length=255,
        verbose_name="Dataset Sütun Adı",
        help_text="Ham CSV'deki sütun ismi.",
    )

    field_type = models.CharField(
        max_length=16,
        choices=FieldType.choices,
        verbose_name="Alan Tipi",
    )
    number_subtype = models.CharField(
        max_length=8,
        choices=NumberSubtype.choices,
        blank=True,
        verbose_name="Sayısal Tip",
    )

    # Kullanıcıya görünen başlık ve açıklama
    title = models.CharField(max_length=255, verbose_name="Soru Başlığı")
    description = models.TextField(blank=True, verbose_name="Açıklama / Yardım Metni")

    # Sayısal alanlar için sınırlar (slider)
    min_value = models.FloatField(null=True, blank=True)
    max_value = models.FloatField(null=True, blank=True)
    step = models.FloatField(null=True, blank=True)

    # Select alanlar için seçenek listesi
    # Örn: [{"label": "Kadın", "value": 0}, {"label": "Erkek", "value": 1}]
    options = models.JSONField(default=list, blank=True)

    is_required = models.BooleanField(default=True, verbose_name="Zorunlu mu?")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Anket Sorusu"
        verbose_name_plural = "Anket Soruları"

    def __str__(self):
        return f"{self.poll.project.name} - {self.title}"


class PollResponse(models.Model):
    """
    Bir kullanıcının doldurduğu anket.
    Aynı kullanıcıyı engellemek için IP / UA / cookie_id de tutulur.
    """

    poll = models.ForeignKey(
        PollConfig,
        on_delete=models.CASCADE,
        related_name="responses",
        verbose_name="Anket",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    client_ip = models.CharField(max_length=64, blank=True)
    user_agent = models.CharField(max_length=400, blank=True)
    cookie_id = models.CharField(max_length=64, blank=True)

    # İleride buraya model tahmini, olasılık gibi alanlar eklenebilir
    predicted_label = models.FloatField(null=True, blank=True)
    predicted_proba = models.FloatField(null=True, blank=True)

    class Meta:
        verbose_name = "Anket Yanıtı"
        verbose_name_plural = "Anket Yanıtları"

    def __str__(self):
        return f"{self.poll} - Yanıt #{self.id}"


class PollAnswer(models.Model):
    """
    Tek bir soruya verilen yanıt.
    Ham değer ve sayısal karşılığı birlikte tutulur.
    """

    response = models.ForeignKey(
        PollResponse,
        on_delete=models.CASCADE,
        related_name="answers",
        verbose_name="Anket Yanıtı",
    )
    question = models.ForeignKey(
        PollQuestion,
        on_delete=models.CASCADE,
        related_name="answers",
        verbose_name="Soru",
    )

    raw_value = models.TextField(verbose_name="Ham Değer")
    numeric_value = models.FloatField(
        null=True,
        blank=True,
        verbose_name="Sayısal Değer",
        help_text="Sayısal ve select alanlar için numeric karşılık.",
    )

    class Meta:
        verbose_name = "Soru Yanıtı"
        verbose_name_plural = "Soru Yanıtları"

    def __str__(self):
        return f"{self.response_id} - {self.question.title}"
