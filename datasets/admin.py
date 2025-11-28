from django.contrib import admin

from .models import (
    Dataset,
    DatasetVersion,
    LabelConfig,
    PreprocessingConfig,
    FeatureEngineeringConfig,
    SplitConfig,
    DatasetSummary,
)


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ("project", "status", "created_at", "updated_at")
    search_fields = ("project__name",)
    list_filter = ("status",)


@admin.register(DatasetVersion)
class DatasetVersionAdmin(admin.ModelAdmin):
    list_display = ("dataset", "name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("dataset__project__name", "name")


@admin.register(LabelConfig)
class LabelConfigAdmin(admin.ModelAdmin):
    list_display = ("dataset_version", "label_column", "is_applied", "applied_at")
    list_filter = ("is_applied",)
    search_fields = ("label_column",)


@admin.register(PreprocessingConfig)
class PreprocessingConfigAdmin(admin.ModelAdmin):
    list_display = ("dataset_version", "encoder_type", "is_applied", "applied_at")
    list_filter = ("encoder_type", "is_applied")


@admin.register(FeatureEngineeringConfig)
class FeatureEngineeringConfigAdmin(admin.ModelAdmin):
    list_display = ("dataset_version", "is_applied", "applied_at")
    list_filter = ("is_applied",)


@admin.register(SplitConfig)
class SplitConfigAdmin(admin.ModelAdmin):
    list_display = ("dataset_version", "strategy", "test_size", "n_splits", "created_at")
    list_filter = ("strategy",)
    search_fields = ("dataset_version__dataset__project__name",)


@admin.register(DatasetSummary)
class DatasetSummaryAdmin(admin.ModelAdmin):
    list_display = ("dataset_version", "row_count", "column_count", "missing_cells", "updated_at")
    search_fields = ("dataset_version__dataset__project__name",)
