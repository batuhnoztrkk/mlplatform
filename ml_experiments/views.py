from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required

from projects.models import Project
from .models import ModelConfig, ModelRun, Algorithm
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .tasks import train_model_task, train_all_models_task
from datasets.models import DatasetVersion, SplitConfig


@login_required
def algorithm_detail(request, project_slug, algorithm_key):
    project = get_object_or_404(Project, slug=project_slug, owner=request.user)

    # Algoritma başlık
    algorithm_display = Algorithm(algorithm_key).label

    # O proje + algoritma için tüm preset ModelConfig kayıtları
    configs = (
        ModelConfig.objects
        .filter(project=project, algorithm=algorithm_key, is_active=True)
        .order_by("order", "id")
    )

    # İlk tab default seçili olacak
    selected_config_id = request.GET.get("config")
    if selected_config_id:
        selected_config = get_object_or_404(ModelConfig, id=selected_config_id, project=project)
    else:
        selected_config = configs.first()

    # Seçilen config’in son run’u
    last_run = (
        ModelRun.objects
        .filter(config=selected_config)
        .order_by("-created_at")
        .select_related("config", "dataset_version", "split_config")
        .first()
    )

    context = {
        "project": project,
        "algorithm_key": algorithm_key,
        "algorithm_display": algorithm_display,
        "configs": configs,
        "selected_config": selected_config,
        "last_run": last_run,
    }

    return render(request, "projects/detail.html", context)

@require_POST
@login_required
def api_train_single_model(request, config_id):
    config = get_object_or_404(ModelConfig, id=config_id, project__owner=request.user)

    # Dataset ve split gerekli
    dataset_version = (
        DatasetVersion.objects.filter(dataset__project=config.project)
        .order_by("-created_at")
        .first()
    )
    split_config = (
        SplitConfig.objects.filter(dataset_version=dataset_version)
        .order_by("-created_at")
        .first()
    )

    if not dataset_version or not split_config:
        return JsonResponse({
            "ok": False,
            "error": "Dataset veya Train/Test Split hazır değil."
        }, status=400)

    # Celery task tetikle
    task_id = train_model_task.delay(
        config.id,
        dataset_version.id,
        split_config.id
    )

    return JsonResponse({
        "ok": True,
        "message": f"{config.name} modeli için eğitim başlatıldı.",
        "task_id": str(task_id),
    })

@require_POST
@login_required
def api_train_all_models(request, project_slug, algorithm_key):
    project = get_object_or_404(Project, slug=project_slug, owner=request.user)

    # Config listesi
    configs = ModelConfig.objects.filter(
        project=project,
        algorithm=algorithm_key,
        is_active=True,
    ).order_by("order")

    if not configs.exists():
        return JsonResponse({"ok": False, "error": "Bu algoritma için aktif config yok."}, status=400)

    dataset_version = (
        DatasetVersion.objects.filter(dataset__project=project)
        .order_by("-created_at")
        .first()
    )
    split_config = (
        SplitConfig.objects.filter(dataset_version=dataset_version)
        .order_by("-created_at")
        .first()
    )

    if not dataset_version or not split_config:
        return JsonResponse({
            "ok": False,
            "error": "Dataset veya Train/Test Split hazır değil."
        }, status=400)

    # Celery task
    task_id = train_all_models_task.delay(
        project.id,
        algorithm_key,
        dataset_version.id,
        split_config.id
    )

    return JsonResponse({
        "ok": True,
        "message": f"{algorithm_key} için tüm modeller eğitime alındı.",
        "task_id": str(task_id),
    })