import pandas as pd
from celery import shared_task
from django.utils import timezone

from core.tasks import ProgressTask
from .models import Dataset, DatasetSummary, LabelConfig, FeatureEngineeringConfig, SplitConfig


@shared_task(bind=True, base=ProgressTask)
def recompute_label_distribution_task(self, label_config_id: int):
    """
    LabelConfig’e göre veri setinin etiket dağılımını (0/1 adetleri) ve
    basit bir histogram metadata'sını hesaplar. Sonuçları DatasetSummary içine yazar.
    """
    try:
        label_config = LabelConfig.objects.select_related(
            "dataset_version", "dataset_version__dataset", "dataset_version__dataset__project"
        ).get(id=label_config_id)
    except LabelConfig.DoesNotExist:
        return

    dataset = label_config.dataset_version.dataset
    project = dataset.project
    project_id = project.id

    self.send_progress(project_id, 5, "Etiket dağılımı hesaplanıyor...", step="label_distribution")

    if not dataset.original_file:
        self.send_progress(project_id, 100, "Etiket dağılımı için dosya bulunamadı.", step="label_distribution")
        return

    file_path = dataset.original_file.path

    try:
        df = pd.read_csv(file_path)
    except Exception:
        self.send_progress(project_id, 100, "CSV dosyası okunurken hata oluştu.", step="label_distribution")
        return

    col = label_config.label_column
    if col not in df.columns:
        self.send_progress(project_id, 100, "Etiket sütunu CSV'de bulunamadı.", step="label_distribution")
        return

    # Değerleri string'e çevirip normalize et
    series = df[col].astype(str).str.strip()

    positive_set = set(label_config.positive_values)
    negative_set = set(label_config.negative_values)

    mapped = []
    for v in series:
        if v in positive_set:
            mapped.append(1)
        elif v in negative_set:
            mapped.append(0)
        else:
            # Bilinmeyenleri şimdilik None olarak işaretleyelim
            mapped.append(None)

    # 0/1 dağılımı
    total_zeros = sum(1 for v in mapped if v == 0)
    total_ones = sum(1 for v in mapped if v == 1)

    class_balance = {
        "0": int(total_zeros),
        "1": int(total_ones),
    }

    # Basit histogram metadata'sı
    max_count = max(total_zeros, total_ones, 1)
    bars = [
        {
            "label": "0",
            "count": int(total_zeros),
            "height": int(total_zeros / max_count * 100),
        },
        {
            "label": "1",
            "count": int(total_ones),
            "height": int(total_ones / max_count * 100),
        },
    ]
    charts_meta = {
        "label_histogram": {
            "bars": bars,
            "updated_at": timezone.now().isoformat(),
        }
    }

    # Summary kaydını güncelle
    summary, _created = DatasetSummary.objects.get_or_create(
        dataset_version=label_config.dataset_version
    )
    summary.class_balance = class_balance
    summary.charts_meta.update(charts_meta)
    summary.save(update_fields=["class_balance", "charts_meta", "updated_at"])

    self.send_progress(
        project_id,
        100,
        "Etiket dağılımı ve histogram başarıyla güncellendi.",
        step="label_distribution",
    )


@shared_task(bind=True, base=ProgressTask)
def run_feature_engineering_task(self, feature_config_id: int):
    """
    FeatureEngineeringConfig'e göre basit bir feature selection / extraction işlemini
    arka planda çalıştıran task. Şimdilik sadece konfigüre edilen sütunları 'seçili' kabul ediyor.
    İleride sklearn ile gerçek variance threshold / PCA uygulanabilir.
    """
    try:
        fe = FeatureEngineeringConfig.objects.select_related(
            "dataset_version", "dataset_version__dataset", "dataset_version__dataset__project"
        ).get(id=feature_config_id)
    except FeatureEngineeringConfig.DoesNotExist:
        return

    dataset = fe.dataset_version.dataset
    project_id = dataset.project.id

    self.send_progress(project_id, 10, "Özellik mühendisliği başlatıldı.", step="feature_engineering")

    # Basit placeholder: tüm kolonları seçili kabul edelim (ileride gerçek seçim gelecek)
    summary = None
    try:
        summary = fe.dataset_version.summary
    except DatasetSummary.DoesNotExist:
        summary = None

    selected_features = summary.preview_columns if summary else []

    fe.selected_features = selected_features
    fe.is_applied = True
    fe.applied_at = timezone.now()
    fe.save(update_fields=["selected_features", "is_applied", "applied_at"])

    self.send_progress(project_id, 100, "Özellik mühendisliği tamamlandı.", step="feature_engineering")


@shared_task(bind=True, base=ProgressTask)
def run_split_task(self, split_config_id: int):
    """
    SplitConfig'e göre train/test oranını ve stratejiyi kullanarak
    basit bir 'split' işlemini simüle eder. Şimdilik sadece summary üzerinde
    sınıf dağılımı bilgisi ile çalışıyoruz; gerçek train/test setleri
    model eğitim task'leri sırasında oluşturulacak.
    """
    try:
        split = SplitConfig.objects.select_related(
            "dataset_version", "dataset_version__dataset", "dataset_version__dataset__project"
        ).get(id=split_config_id)
    except SplitConfig.DoesNotExist:
        return

    dataset = split.dataset_version.dataset
    project_id = dataset.project.id

    self.send_progress(project_id, 20, "Train/Test split işlemi başlatıldı.", step="split")

    # Şimdilik sadece bildirim yapan stub; gerçek split'i model eğitim task'lerine bırakacağız.
    # İleride burada stratified train_test_split ile train/test class_balance gibi bilgiler hesaplanabilir.

    self.send_progress(project_id, 100, "Train/Test split ayarları uygulandı.", step="split")
