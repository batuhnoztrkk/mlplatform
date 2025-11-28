from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required

from projects.models import Project
from .models import ModelConfig, ModelRun, Algorithm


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
