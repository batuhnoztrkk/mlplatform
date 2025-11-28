from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required

from projects.models import Project
from .models import ModelConfig, ModelRun, Algorithm, ModelRunStatus, ModelMetrics, MetricScope
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .tasks import train_model_task, train_all_models_task
from datasets.models import DatasetVersion, SplitConfig

from django.contrib import messages


@login_required
def algorithm_detail(request, project_slug, algorithm_key):
    project = get_object_or_404(Project, slug=project_slug, owner=request.user)

    algorithm_display = Algorithm(algorithm_key).label

    configs = (
        ModelConfig.objects
        .filter(project=project, algorithm=algorithm_key, is_active=True)
        .order_by("order", "id")
    )

    selected_config_id = request.GET.get("config")
    if selected_config_id:
        selected_config = get_object_or_404(ModelConfig, id=selected_config_id, project=project)
    else:
        selected_config = configs.first()

    last_run = None
    if selected_config:
        last_run = (
            ModelRun.objects
            .filter(config=selected_config)
            .select_related("config", "dataset_version", "split_config", "artifacts")
            .order_by("-created_at")
            .first()
        )

    # -----------------------------
    # EN İYİ MODELİ BUL
    # -----------------------------
    best_run = None
    best_metrics = None
    best_score = None  # (accuracy, f1, roc_auc, balanced_acc)

    all_runs = (
        ModelRun.objects
        .filter(
            config__project=project,
            config__algorithm=algorithm_key,
            status=ModelRunStatus.SUCCESS,
        )
        .select_related("config")
        .prefetch_related("metrics")
    )

    for run in all_runs:
        test_metrics = None
        for m in run.metrics.all():
            if m.scope == MetricScope.TEST:
                test_metrics = m
                break

        if not test_metrics or test_metrics.accuracy is None:
            continue

        score_tuple = (
            test_metrics.accuracy or 0.0,
            test_metrics.f1_score or 0.0,
            test_metrics.roc_auc or 0.0,
            test_metrics.balanced_accuracy or 0.0,
        )

        if best_score is None or score_tuple > best_score:
            best_score = score_tuple
            best_run = run
            best_metrics = test_metrics

    context = {
        "project": project,
        "algorithm_key": algorithm_key,
        "algorithm_display": algorithm_display,
        "configs": configs,
        "selected_config": selected_config,
        "last_run": last_run,
        "best_run": best_run,
        "best_metrics": best_metrics,
    }

    return render(request, "projects/detail.html", context)

@require_POST
@login_required
def api_train_single_model(request, config_id):
    config = get_object_or_404(
        ModelConfig,
        id=config_id,
        project__owner=request.user,
    )

    # Dataset ve split gerekli
    dataset_version = (
        DatasetVersion.objects
        .filter(dataset__project=config.project)
        .order_by("-created_at")
        .first()
    )
    split_config = (
        SplitConfig.objects
        .filter(dataset_version=dataset_version)
        .order_by("-created_at")
        .first()
    )

    if not dataset_version or not split_config:
        messages.error(
            request,
            "Dataset veya Train/Test split hazır değil. Önce veri seti sekmesinde ayarları tamamlayın."
        )
        return redirect(
            "ml_experiments:algorithm_detail",
            project_slug=config.project.slug,
            algorithm_key=config.algorithm,
        )

    # Celery task tetikle
    train_model_task.delay(
        config.id,
        dataset_version.id,
        split_config.id,
    )

    messages.success(
        request,
        f"'{config.name}' modeli için eğitim kuyruğa alındı."
    )

    return redirect(
        "ml_experiments:algorithm_detail",
        project_slug=config.project.slug,
        algorithm_key=config.algorithm,
    )

@require_POST
@login_required
def api_train_all_models(request, project_slug, algorithm_key):
    project = get_object_or_404(Project, slug=project_slug, owner=request.user)

    # Config listesi
    configs = (
        ModelConfig.objects
        .filter(project=project, algorithm=algorithm_key, is_active=True)
        .order_by("order")
    )

    if not configs.exists():
        messages.error(
            request,
            "Bu algoritma için aktif konfigürasyon bulunamadı."
        )
        return redirect(
            "ml_experiments:algorithm_detail",
            project_slug=project.slug,
            algorithm_key=algorithm_key,
        )

    dataset_version = (
        DatasetVersion.objects
        .filter(dataset__project=project)
        .order_by("-created_at")
        .first()
    )
    split_config = (
        SplitConfig.objects
        .filter(dataset_version=dataset_version)
        .order_by("-created_at")
        .first()
    )

    if not dataset_version or not split_config:
        messages.error(
            request,
            "Dataset veya Train/Test split hazır değil. Önce veri seti sekmesinde ayarları tamamlayın."
        )
        return redirect(
            "ml_experiments:algorithm_detail",
            project_slug=project.slug,
            algorithm_key=algorithm_key,
        )

    # Celery task – her config için train_model_task çağıran batch task
    train_all_models_task.delay(
        project.id,
        algorithm_key,
        dataset_version.id,
        split_config.id,
    )

    messages.success(
        request,
        f"{Algorithm(algorithm_key).label} için tüm konfigürasyonlar kuyruğa alındı."
    )

    return redirect(
        "ml_experiments:algorithm_detail",
        project_slug=project.slug,
        algorithm_key=algorithm_key,
    )