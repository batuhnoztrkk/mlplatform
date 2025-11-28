from django.contrib import admin
from .models import (
    ModelConfig,
    ModelRun,
    ModelMetrics,
    ModelArtifacts,
)


@admin.register(ModelConfig)
class ModelConfigAdmin(admin.ModelAdmin):
    list_display = ("project", "algorithm", "name", "order", "is_active", "created_at")
    list_filter = ("algorithm", "is_active", "project")
    search_fields = ("name", "description", "project__name")
    ordering = ("project", "algorithm", "order")


@admin.register(ModelRun)
class ModelRunAdmin(admin.ModelAdmin):
    list_display = ("id", "config", "status", "created_at", "started_at", "finished_at")
    list_filter = ("status", "config__algorithm", "config__project")
    search_fields = ("config__name", "error_message")
    readonly_fields = ("created_at", "started_at", "finished_at")


@admin.register(ModelMetrics)
class ModelMetricsAdmin(admin.ModelAdmin):
    list_display = ("run", "scope", "accuracy", "precision", "recall", "f1_score", "roc_auc")
    list_filter = ("scope", "run__config__algorithm")
    search_fields = ("run__config__name",)


@admin.register(ModelArtifacts)
class ModelArtifactsAdmin(admin.ModelAdmin):
    list_display = ("run", "model_file", "confusion_matrix_image", "roc_curve_image")
    readonly_fields = ("created_at",)
