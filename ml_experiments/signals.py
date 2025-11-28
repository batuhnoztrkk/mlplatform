# ml_experiments/signals.py

from django.db.models.signals import post_save
from django.dispatch import receiver

from projects.models import Project
from ml_experiments.services.model_config_seeder import seed_model_configs_for_project


@receiver(post_save, sender=Project)
def create_default_model_configs(sender, instance, created, **kwargs):
    """
    Bir proje ilk oluşturulduğunda trainer'ların PRESETS listelerini okuyarak
    otomatik ModelConfig üretir.
    """
    if created:
        seed_model_configs_for_project(instance)
