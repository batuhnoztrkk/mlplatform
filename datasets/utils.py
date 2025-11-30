import pandas as pd
from django.utils import timezone

from .models import Dataset, DatasetSummary, ColumnSelectionConfig, PreprocessingConfig


def build_dataset_summary(dataset: Dataset) -> DatasetSummary | None:
    """
    Veri seti için temel özet bilgileri üretir.
    Öncelik sırası:
    1) PreprocessingConfig.processed_file (varsa)
    2) ColumnSelectionConfig.processed_file (varsa)
    3) Orijinal CSV

    Burada sütunlara ekstra parsing yapmayız; CSV'de ne varsa onu gösteririz.
    """

    active_version = dataset.versions.filter(is_active=True).first()
    if not active_version:
        return None

    file_field = None

    # 1) Preprocessing CSV
    try:
        preprocessing_config = active_version.preprocessing_config
    except PreprocessingConfig.DoesNotExist:
        preprocessing_config = None

    if preprocessing_config and preprocessing_config.is_applied and preprocessing_config.processed_file:
        file_field = preprocessing_config.processed_file
    else:
        # 2) ColumnSelection CSV
        try:
            column_config = active_version.column_config
        except ColumnSelectionConfig.DoesNotExist:
            column_config = None

        if column_config and column_config.is_applied and column_config.processed_file:
            file_field = column_config.processed_file
        else:
            # 3) Orijinal CSV
            file_field = dataset.original_file

    if not file_field:
        return None

    try:
        df = pd.read_csv(file_field.path)
    except Exception:
        return None

    row_count = int(df.shape[0])
    column_count = int(df.shape[1])
    missing_cells = int(df.isna().sum().sum())

    max_cols = min(1000, column_count)
    preview_columns = list(df.columns[:max_cols])
    preview_sample = df[preview_columns].head(15).to_dict(orient="records")

    summary, _ = DatasetSummary.objects.get_or_create(dataset_version=active_version)
    summary.row_count = row_count
    summary.column_count = column_count
    summary.missing_cells = missing_cells
    summary.preview_columns = preview_columns
    summary.preview_sample = preview_sample
    summary.updated_at = timezone.now()
    summary.save()

    return summary