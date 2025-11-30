from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.utils import timezone
from django.core.files.base import ContentFile
import pandas as pd
from projects.models import Project
from .models import (
    Dataset,
    DatasetVersion,
    LabelConfig,
    PreprocessingConfig,
    FeatureEngineeringConfig,
    SplitConfig,
    DatasetSummary,
    ColumnSelectionConfig
)
from .tasks import (
    recompute_label_distribution_task,
    run_feature_engineering_task,
    run_split_task,
    run_preprocessing_task,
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
        preprocessing_config, _created = PreprocessingConfig.objects.update_or_create(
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

        # Vektörleştirme işini hemen arka planda başlat
        run_preprocessing_task.delay(preprocessing_config.id)

        messages.success(
            request,
            "Metinsel sütun ve encoder ayarları kaydedildi. Vektörleştirme arka planda başlatıldı."
        )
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

class ColumnConfigUpdateView(LoginRequiredMixin, View):
    """
    Kullanılacak sütunları ve kategorik -> sayısal mapping ayarlarını kaydeder.
    Yeni bir CSV üretir ve ColumnSelectionConfig.processed_file içine yazar.
    """

    def post(self, request, slug, *args, **kwargs):

        print("\n\n==============================")
        print("📌 [DEBUG] ColumnConfigUpdateView ÇALIŞTI")
        print("==============================\n")

        print("📌 [DEBUG] POST:", dict(request.POST))

        project = get_object_or_404(Project, slug=slug, owner=request.user)
        dataset = getattr(project, "dataset", None)

        if not dataset or not dataset.original_file:
            messages.error(request, "Önce bir CSV veri seti yüklemelisiniz.")
            return redirect("projects:detail", slug=project.slug)

        active_version = dataset.versions.filter(is_active=True).first()
        if not active_version:
            messages.error(request, "Aktif veri seti versiyonu bulunamadı.")
            return redirect("projects:detail", slug=project.slug)

        print("📌 [DEBUG] Active Version:", active_version)

        # Label config
        try:
            label_config = active_version.label_config
            label_column = label_config.label_column if label_config.is_applied else None
        except LabelConfig.DoesNotExist:
            label_config = None
            label_column = None

        print("📌 [DEBUG] Label Column:", label_column)

        # Hangi CSV'den başlayacağımıza karar verelim:
        # 1) Preprocessing sonucu
        # 2) Sütun konfigürasyonu sonucu
        # 3) Orijinal CSV
        file_field = None

        try:
            preprocessing_config = active_version.preprocessing_config
        except PreprocessingConfig.DoesNotExist:
            preprocessing_config = None

        if preprocessing_config and preprocessing_config.is_applied and preprocessing_config.processed_file:
            file_field = preprocessing_config.processed_file
            print("📌 [DEBUG] ColumnConfig için preprocessing CSV kullanılacak:", file_field.path)
        else:
            try:
                existing_column_config = active_version.column_config
            except ColumnSelectionConfig.DoesNotExist:
                existing_column_config = None

            if existing_column_config and existing_column_config.is_applied and existing_column_config.processed_file:
                file_field = existing_column_config.processed_file
                print("📌 [DEBUG] ColumnConfig için column_config CSV kullanılacak:", file_field.path)
            else:
                file_field = dataset.original_file
                print("📌 [DEBUG] ColumnConfig için orijinal CSV kullanılacak:", file_field.path)

        # CSV oku
        try:
            df = pd.read_csv(file_field.path)
            print("📌 [DEBUG] CSV OKUNDU ->", df.shape)
        except Exception as e:
            print("❌ [DEBUG] CSV okunamadı:", str(e))
            messages.error(request, "CSV dosyası okunurken hata oluştu.")
            return redirect("projects:detail", slug=project.slug)

        # Kolon isimleri
        column_names = df.columns.tolist()
        print("📌 [DEBUG] CSV Kolonları:", column_names)

        included_columns = []
        categorical_mappings = {}

        # FRONTEND → use_<colname>, map_<colname> formatı kullanıyor
        for col_name in column_names:
            print(f"\n📌 [DEBUG] Kolon işleniyor: {col_name}")

            include_flag = request.POST.get(f"use_{col_name}")
            mapping_raw = request.POST.get(f"map_{col_name}", "").strip()

            print("   ├─ include_flag:", include_flag)
            print("   ├─ mapping_raw:", mapping_raw)

            # Etiket sütunu → her zaman include
            if label_column and col_name == label_column:
                included_columns.append(col_name)
                print("   ✔️ Label kolonu → otomatik dahil edildi")
            else:
                if include_flag == "on":
                    included_columns.append(col_name)
                    print("   ✔️ Kolon include edildi")
                else:
                    print("   ❌ Kolon include edilmedi")

            # Label sütununa mapping YASAK
            if label_column and col_name == label_column:
                continue

            # Mapping varsa işleyelim
            if mapping_raw:
                mapping_dict = {}
                for chunk in mapping_raw.split(";"):
                    chunk = chunk.strip()
                    if not chunk:
                        continue

                    if "=" in chunk:
                        key, val = chunk.split("=", 1)
                    else:
                        key, val = chunk, chunk

                    key = key.strip()
                    val = val.strip()

                    try:
                        mapping_dict[key] = float(val)
                    except ValueError:
                        print("   ⚠️ Mapping değeri sayıya çevrilemedi:", chunk)

                if mapping_dict:
                    categorical_mappings[col_name] = mapping_dict
                    print("   ✔️ Mapping uygulandı:", mapping_dict)

        # Hiç kolon seçilmediyse tüm kolonları kullan
        if not included_columns:
            included_columns = column_names.copy()
            print("\n⚠️ Hiç kolon seçilmedi → tüm kolonlar include edildi")

        print("\n📌 [DEBUG] Son included_columns:", included_columns)
        print("📌 [DEBUG] Son categorical_mappings:", categorical_mappings)

        # DF filtrele
        df = df[included_columns]

        # Mapping uygula
        for col, mapping in categorical_mappings.items():
            if col not in df.columns:
                continue

            print(f"📌 [DEBUG] Mapping uygulanıyor: {col}")

            series_str = df[col].astype(str).str.strip()

            def _map_value(v: str):
                if v in mapping:
                    return mapping[v]
                try:
                    return float(v)
                except ValueError:
                    return None

            df[col] = series_str.map(_map_value)

        # Yeni CSV oluştur
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        filename = f"{project.slug}_{active_version.id}_columns.csv"

        # Database'e kaydet
        column_config, _created = ColumnSelectionConfig.objects.update_or_create(
            dataset_version=active_version,
            defaults={
                "included_columns": included_columns,
                "categorical_mappings": categorical_mappings,
                "is_applied": True,
                "applied_at": timezone.now(),
            },
        )

        column_config.processed_file.save(filename, ContentFile(csv_bytes), save=True)

        print("📌 [DEBUG] processed_file kaydedildi:", column_config.processed_file.name)

        # Özet güncelle
        build_dataset_summary(dataset)

        print("📌 [DEBUG] Dataset summary güncellendi.\n")

        messages.success(request, "Sütun seçimi & mapping ayarları kaydedildi.")

        return redirect("projects:detail", slug=project.slug)