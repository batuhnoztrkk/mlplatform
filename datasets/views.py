from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.utils import timezone

from projects.models import Project
from .models import Dataset, DatasetVersion, LabelConfig, PreprocessingConfig
from .utils import build_dataset_summary

class DatasetUploadView(LoginRequiredMixin, View):
    """
    Proje için CSV dosyasını yükleyen view.
    Eğer proje için Dataset yoksa oluşturur, varsa dosyayı günceller.
    Sonrasında proje detay sayfasına geri yönlendirir.
    """

    def get(self, request, slug, *args, **kwargs):
        return redirect("projects:detail", slug=slug)

    def post(self, request, slug, *args, **kwargs):
        project = get_object_or_404(Project, slug=slug, owner=request.user)
        csv_file = request.FILES.get("csv_file")

        if not csv_file:
            messages.error(request, "Lütfen bir CSV dosyası seçin.")
            return redirect("projects:detail", slug=project.slug)

        # Proje için dataset yoksa oluştur, varsa güncelle
        dataset, _created = Dataset.objects.get_or_create(project=project)
        dataset.original_file = csv_file
        dataset.status = Dataset.STATUS_UPLOADED
        dataset.save()

        # Varsayılan versiyon yoksa oluştur
        if not dataset.versions.exists():
            DatasetVersion.objects.create(
                dataset=dataset,
                name="Varsayılan Versiyon",
                is_active=True,
            )

        # CSV yüklendikten hemen sonra özet & önizleme üret
        build_dataset_summary(dataset)

        messages.success(
            request,
            "Veri seti yüklendi ve temel önizleme hazırlandı."
        )
        return redirect("projects:detail", slug=project.slug)

class LabelConfigUpdateView(LoginRequiredMixin, View):
    """
    Etiket sütunu seçim ve 0/1 mapping ayarlarını güncelleyen view.
    Şimdilik sadece konfigürasyonu kaydeder ve temel bir doğrulama yapar.
    """

    def post(self, request, slug, *args, **kwargs):
        project = get_object_or_404(Project, slug=slug, owner=request.user)
        dataset = getattr(project, "dataset", None)

        if not dataset or not dataset.original_file:
            messages.error(request, "Önce bu proje için bir CSV veri seti yüklemelisiniz.")
            return redirect("projects:detail", slug=project.slug)

        active_version = dataset.versions.filter(is_active=True).first()
        if not active_version:
            messages.error(request, "Aktif bir veri seti versiyonu bulunamadı.")
            return redirect("projects:detail", slug=project.slug)

        # Form alanları
        label_column = request.POST.get("label_column")
        positive_values_raw = request.POST.get("positive_values", "")
        negative_values_raw = request.POST.get("negative_values", "")

        if not label_column:
            messages.error(request, "Lütfen bir etiket sütunu seçin.")
            return redirect("projects:detail", slug=project.slug)

        # Değerleri virgülle ayrılmış string'den listeye çevir
        positive_values = [v.strip() for v in positive_values_raw.split(",") if v.strip()]
        negative_values = [v.strip() for v in negative_values_raw.split(",") if v.strip()]

        if not positive_values or not negative_values:
            messages.error(request, "Pozitif ve negatif değerleri boş bırakmayın.")
            return redirect("projects:detail", slug=project.slug)

        # Basit doğrulama: label_column, summary'deki kolonlar içinde olmalı
        summary = None
        try:
            summary = active_version.summary
        except DatasetSummary.DoesNotExist:
            # Summary yoksa yeniden oluşturmaya çalışalım
            summary = build_dataset_summary(dataset)

        if not summary:
            messages.error(request, "Veri seti özeti oluşturulamadı. Lütfen CSV dosyanızı kontrol edin.")
            return redirect("projects:detail", slug=project.slug)

        if label_column not in summary.preview_columns:
            messages.error(request, "Seçilen etiket sütunu veri setinde bulunamadı.")
            return redirect("projects:detail", slug=project.slug)

        # Burada daha ileri doğrulama yapılabilir (pandas ile unique değer kontrolü gibi).
        # Şimdilik sadece konfigürasyonu kaydediyoruz.

        LabelConfig.objects.update_or_create(
            dataset_version=active_version,
            defaults={
                "label_column": label_column,
                "positive_values": positive_values,
                "negative_values": negative_values,
                "is_applied": True,
                "applied_at": timezone.now(),
            },
        )

        messages.success(request, "Etiket sütunu ve 0/1 mapping ayarları kaydedildi.")
        return redirect("projects:detail", slug=project.slug)


class PreprocessingConfigUpdateView(LoginRequiredMixin, View):
    """
    Metinsel sütunların vektöre çevrilmesi için hangi sütunların seçileceğini
    ve hangi encoder tipinin kullanılacağını belirleyen konfigürasyonu kaydeder.
    """

    def post(self, request, slug, *args, **kwargs):
        project = get_object_or_404(Project, slug=slug, owner=request.user)
        dataset = getattr(project, "dataset", None)

        if not dataset or not dataset.original_file:
            messages.error(request, "Önce bu proje için bir CSV veri seti yüklemelisiniz.")
            return redirect("projects:detail", slug=project.slug)

        active_version = dataset.versions.filter(is_active=True).first()
        if not active_version:
            messages.error(request, "Aktif bir veri seti versiyonu bulunamadı.")
            return redirect("projects:detail", slug=project.slug)

        # LabelConfig uygulanmadan preprocessing ayarına izin vermiyoruz
        try:
            label_config = active_version.label_config
        except LabelConfig.DoesNotExist:
            label_config = None

        if not label_config or not label_config.is_applied:
            messages.error(request, "Önce etiket sütununu yapılandırmalısınız.")
            return redirect("projects:detail", slug=project.slug)

        text_columns = request.POST.getlist("text_columns")
        encoder_type = request.POST.get("encoder_type") or PreprocessingConfig.ENCODER_ONE_HOT

        # Kolon kontrolü (özet üzerinden doğrulama)
        summary = None
        try:
            summary = active_version.summary
        except DatasetSummary.DoesNotExist:
            summary = build_dataset_summary(dataset)

        if not summary:
            messages.error(request, "Veri seti özeti oluşturulamadı. Lütfen CSV dosyanızı kontrol edin.")
            return redirect("projects:detail", slug=project.slug)

        invalid_cols = [c for c in text_columns if c not in summary.preview_columns]
        if invalid_cols:
            messages.error(request, f"Geçersiz sütun(lar): {', '.join(invalid_cols)}")
            return redirect("projects:detail", slug=project.slug)

        # Konfigürasyonu kaydet
        PreprocessingConfig.objects.update_or_create(
            dataset_version=active_version,
            defaults={
                "text_columns": text_columns,
                "encoder_type": encoder_type,
                # Şimdilik sadece konfigüre edildi; ağır encoding işlemi
                # ileride Celery task ile yapılacak.
                "is_applied": False,
                "applied_at": None,
            },
        )

        messages.success(request, "Metinsel sütun ve encoder ayarları kaydedildi.")
        return redirect("projects:detail", slug=project.slug)