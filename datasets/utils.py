import pandas as pd  # requirements.txt içinde olduğundan emin ol
from django.db import transaction

from .models import Dataset, DatasetSummary, DatasetVersion


def build_dataset_summary(dataset: Dataset, max_preview_rows: int = 5) -> DatasetSummary | None:
    """
    Verilen dataset için aktif versiyonu bulur, CSV dosyasını okur
    ve DatasetSummary kaydını oluşturup günceller.

    Şimdilik sadece temel istatistikler ve küçük bir tablo önizlemesi üretiliyor.
    İleride buraya sınıf dağılımı, histogram vb. grafik verileri de ekleyeceğiz.
    """
    if not dataset.original_file:
        return None

    # Aktif versiyon yoksa özet üretmenin bir anlamı yok
    active_version: DatasetVersion | None = dataset.versions.filter(is_active=True).first()
    if not active_version:
        return None

    file_path = dataset.original_file.path

    # CSV'yi pandas ile oku (ileride chunk'lı hale getirilebilir)
    try:
        df = pd.read_csv(file_path)
    except Exception:
        # Burada hatayı loglayıp UI'da anlamlı bir mesaj gösterebiliriz.
        # Şimdilik özet üretmeden sessizce çıkıyoruz.
        return None

    # Temel istatistikler
    row_count = int(df.shape[0])
    column_count = int(df.shape[1])
    missing_cells = int(df.isna().sum().sum())

    # Önizleme için küçük bir parça
    preview_df = df.head(max_preview_rows)
    preview_columns = list(preview_df.columns)
    preview_sample = preview_df.to_dict(orient="records")

    # Şimdilik sınıf dağılımı ve grafik metadata boş kalsın
    class_balance: dict = {}
    charts_meta: dict = {}

    with transaction.atomic():
        summary, _created = DatasetSummary.objects.get_or_create(
            dataset_version=active_version
        )
        summary.row_count = row_count
        summary.column_count = column_count
        summary.missing_cells = missing_cells
        summary.preview_columns = preview_columns
        summary.preview_sample = preview_sample
        summary.class_balance = class_balance
        summary.charts_meta = charts_meta
        summary.save()

    return summary
