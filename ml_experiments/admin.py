from django.contrib import admin
import csv
from django.http import HttpResponse
from .models import (
    ModelConfig,
    ModelRun,
    ModelMetrics,
    ModelArtifacts,
)


@admin.action(description="Seçili konfigürasyonlardaki tüm run'ları CSV olarak indir")
def export_runs_to_csv(modeladmin, request, queryset):
    """
    Seçilen ModelConfig kayıtlarının tüm ModelRun + Metrics + Artifacts bilgilerini
    tek bir CSV dosyasına döker.
    """
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = "attachment; filename=model_results.csv"

    writer = csv.writer(response)
    writer.writerow([
        "project",
        "algorithm",
        "config_name",
        "hyperparameters",

        "run_id",
        "run_status",
        "run_created_at",
        "run_started_at",
        "run_finished_at",
        "train_duration_seconds",

        "scope",
        "tp", "tn", "fp", "fn",
        "accuracy", "precision", "recall", "specificity",
        "f1_score", "kappa", "roc_auc", "log_loss", "balanced_accuracy",

        "roc_curve_exists",
        "confusion_image_exists",
    ])

    for config in queryset:
        runs = config.runs.all().select_related("config")

        for run in runs:
            # İlgili metrikler
            metrics_map = {m.scope: m for m in run.metrics.all()}

            # Artifact kontrolü
            artifacts = getattr(run, "artifacts", None)
            roc_exists = bool(artifacts and artifacts.roc_curve_image)
            cm_exists = bool(artifacts and artifacts.confusion_matrix_image)

            for scope, metrics in metrics_map.items():
                writer.writerow([
                    config.project.name,
                    config.get_algorithm_display(),
                    config.name,
                    config.hyperparameters,

                    run.id,
                    run.status,
                    run.created_at,
                    run.started_at,
                    run.finished_at,
                    run.duration,

                    scope,
                    metrics.tp,
                    metrics.tn,
                    metrics.fp,
                    metrics.fn,
                    metrics.accuracy,
                    metrics.precision,
                    metrics.recall,
                    metrics.specificity,
                    metrics.f1_score,
                    metrics.kappa,
                    metrics.roc_auc,
                    metrics.log_loss,
                    metrics.balanced_accuracy,

                    roc_exists,
                    cm_exists,
                ])

    return response


@admin.register(ModelConfig)
class ModelConfigAdmin(admin.ModelAdmin):
    list_display = ("project", "algorithm", "name", "order", "is_active", "created_at")
    list_filter = ("algorithm", "is_active", "project")
    search_fields = ("name", "description", "project__name")
    ordering = ("project", "algorithm", "order")

    actions = [export_runs_to_csv]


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
