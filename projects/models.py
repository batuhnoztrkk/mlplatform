from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
import uuid


class Project(models.Model):
    """
    Kullanıcının oluşturduğu makine öğrenimi projelerini temsil eden model.
    Her proje benzersiz bir slug ile URL üzerinden erişilebilir.
    """

    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="projects",
        verbose_name="Proje Sahibi"
    )
    name = models.CharField(max_length=255, verbose_name="Proje Adı")
    slug = models.SlugField(
        unique=True,
        max_length=300,
        editable=False,
        verbose_name="URL Slug"
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Oluşturulma Tarihi")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Güncellenme Tarihi")

    class Meta:
        verbose_name = "Proje"
        verbose_name_plural = "Projeler"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        """
        Proje kaydedilirken slug otomatik üretilir.
        Aynı isimde proje olsa bile random ek ile çakışma engellenir.
        """
        if not self.slug:
            base_slug = slugify(self.name)
            unique_id = uuid.uuid4().hex[:6]
            self.slug = f"{base_slug}-{unique_id}"

        super().save(*args, **kwargs)
