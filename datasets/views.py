from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.utils import timezone

from projects.models import Project
from .models import (
    Dataset,
    DatasetVersion,
    LabelConfig,
    PreprocessingConfig,
    FeatureEngineeringConfig,
    SplitConfig,
    DatasetSummary,
)
from .tasks import (
    recompute_label_distribution_task,
    run_feature_engineering_task,
    run_split_task,
)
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

        label_config, _ = LabelConfig.objects.update_or_create(
            dataset_version=active_version,
            defaults={
                "label_column": label_column,
                "positive_values": positive_values,
                "negative_values": negative_values,
                "is_applied": True,
                "applied_at": timezone.now(),
            },
        )

        # Etiket dağılımı ve histogramı arka planda hesapla
        recompute_label_distribution_task.delay(label_config.id)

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

class FeatureEngineeringConfigUpdateView(LoginRequiredMixin, View):
    """
    Feature selection / feature extraction adımlarının temel ayarlarını kaydeder.
    Asıl ağır seçim/hesaplama işlemi Celery task'i ile yapılacaktır.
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

        # Preprocessing yapılmadan feature engineering'e izin vermeyelim
        try:
            preprocessing_config = active_version.preprocessing_config
        except PreprocessingConfig.DoesNotExist:
            preprocessing_config = None

        if not preprocessing_config:
            messages.error(request, "Önce metinsel sütunlar ve encoder ayarlarını yapılandırmalısınız.")
            return redirect("projects:detail", slug=project.slug)

        # Form alanları: checkbox'lardan ve basit parametrelerden okuyalım
        use_variance = bool(request.POST.get("use_variance_threshold"))
        variance_threshold = request.POST.get("variance_threshold") or "0.0"
        use_pca = bool(request.POST.get("use_pca"))
        pca_components = request.POST.get("pca_components") or ""
        imbalance_method = request.POST.get("imbalance_method") or "NONE"
        imbalance_target_ratio_raw = request.POST.get("imbalance_target_ratio") or ""
        imbalance_random_state_raw = request.POST.get("imbalance_random_state") or ""

        imbalance_target_ratio = None
        if imbalance_target_ratio_raw:
            try:
                imbalance_target_ratio = float(imbalance_target_ratio_raw)
            except ValueError:
                imbalance_target_ratio = None

        imbalance_random_state = None
        if imbalance_random_state_raw:
            try:
                imbalance_random_state = int(imbalance_random_state_raw)
            except ValueError:
                imbalance_random_state = None

        selection_methods = {}
        extraction_methods = {}

        if use_variance:
            try:
                thr = float(variance_threshold)
            except ValueError:
                thr = 0.0
            selection_methods["variance_threshold"] = {"threshold": thr}

        if use_pca:
            try:
                n_comp = int(pca_components)
            except ValueError:
                n_comp = None
            extraction_methods["pca"] = {"n_components": n_comp}

        feature_config, _created = FeatureEngineeringConfig.objects.update_or_create(
            dataset_version=active_version,
            defaults={
                "selection_methods": selection_methods,
                "extraction_methods": extraction_methods,
                "is_applied": False,
                "applied_at": None,
                "selected_features": [],
                "imbalance_method": imbalance_method,
                "imbalance_target_ratio": imbalance_target_ratio,
                "imbalance_random_state": imbalance_random_state,
            },
        )

        # Ağır işlemi Celery'e bırak
        run_feature_engineering_task.delay(feature_config.id)

        messages.success(
            request,
            "Özellik mühendisliği ayarları kaydedildi. İşlem arka planda başlatıldı."
        )
        return redirect("projects:detail", slug=project.slug)

class SplitConfigUpdateView(LoginRequiredMixin, View):
    """
    Train/Test bölme ve değerlendirme stratejisi ayarlarını kaydeder.
    Asıl split ve sınıf dağılımı hesaplaması Celery task'i ile yapılacaktır.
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

        # Etiket seçilmeden split ayarı anlamsız
        try:
            label_config = active_version.label_config
        except LabelConfig.DoesNotExist:
            label_config = None

        if not label_config or not label_config.is_applied:
            messages.error(request, "Önce etiket sütununu yapılandırmalısınız.")
            return redirect("projects:detail", slug=project.slug)

        strategy = request.POST.get("strategy") or SplitConfig.STRATEGY_HOLDOUT
        test_size_raw = request.POST.get("test_size") or "0.2"
        n_splits_raw = request.POST.get("n_splits") or ""
        shuffle = bool(request.POST.get("shuffle"))
        stratify = bool(request.POST.get("stratify"))
        random_state_raw = request.POST.get("random_state") or ""

        try:
            test_size = float(test_size_raw)
        except ValueError:
            test_size = 0.2

        n_splits = None
        if strategy == SplitConfig.STRATEGY_CV and n_splits_raw:
            try:
                n_splits = int(n_splits_raw)
            except ValueError:
                n_splits = None

        random_state = None
        if random_state_raw:
            try:
                random_state = int(random_state_raw)
            except ValueError:
                random_state = None

        split_config, _created = SplitConfig.objects.update_or_create(
            dataset_version=active_version,
            defaults={
                "strategy": strategy,
                "test_size": test_size,
                "n_splits": n_splits,
                "shuffle": shuffle,
                "stratify": stratify,
                "random_state": random_state,
            },
        )

        # Split ve sınıf dağılımı için Celery task'i tetikle
        run_split_task.delay(split_config.id)

        messages.success(
            request,
            "Train/Test ve değerlendirme stratejisi ayarları kaydedildi. İşlem arka planda başlatıldı."
        )
        return redirect("projects:detail", slug=project.slug)