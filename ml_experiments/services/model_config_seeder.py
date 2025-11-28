# ml_experiments/services/model_config_seeder.py

from ml_experiments.trainers import TRAINER_REGISTRY
from ml_experiments.models import ModelConfig, Algorithm


def seed_model_configs_for_project(project):
    """
    Bir proje oluşturulduğunda tüm algoritmalar için trainer preset'lerini
    kullanarak ModelConfig kayıtlarını otomatik oluşturur.
    """
    created_any = False

    for algorithm_key, trainer in TRAINER_REGISTRY.items():
        # Eğer trainer'ın PRESETS listesi yoksa atla
        presets = getattr(trainer, "PRESETS", None)
        if not presets:
            continue

        for preset in presets:
            name = preset["name"]
            description = preset.get("description", "")
            hyperparameters = preset.get("hyperparameters", {})
            order = preset.get("order", 0)

            config, created = ModelConfig.objects.get_or_create(
                project=project,
                algorithm=algorithm_key,
                name=name,
                defaults={
                    "description": description,
                    "hyperparameters": hyperparameters,
                    "order": order,
                    "is_active": True,
                },
            )

            if created:
                created_any = True

    return created_any
