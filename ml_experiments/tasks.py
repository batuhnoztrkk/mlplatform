from celery import shared_task
from django.utils import timezone
from core.tasks import ProgressTask

from .models import ModelRun, ModelRunStatus, ModelMetrics, ModelArtifacts
from .trainers import TRAINER_REGISTRY
import traceback


@shared_task(bind=True, base=ProgressTask)
def train_model_task(self, config_id, dataset_version_id, split_config_id):
    self.send_progress(None, 5, "Model eğitimi başlıyor...", step="training_start")

    try:
        # Model oluştur (run)
        run = ModelRun.objects.create(
            config_id=config_id,
            dataset_version_id=dataset_version_id,
            split_config_id=split_config_id,
            status=ModelRunStatus.PENDING
        )

        run.mark_started()

        # Trainer sınıfını bul (registry’den)
        trainer_cls = TRAINER_REGISTRY[run.config.algorithm]
        trainer = trainer_cls()

        self.send_progress(None, 20, "Veriler hazırlanıyor...", step="preparing_data")

        # Eğitim işlemi
        trainer.train(run, progress_callback=self.send_progress)

        run.mark_success()
        self.send_progress(None, 100, "Model eğitimi tamamlandı.", step="training_done")

        return {"run_id": run.id}

    except Exception as e:
        run.mark_failed(str(e))
        traceback.print_exc()
        self.send_progress(None, 100, "Model eğitimi sırasında hata oluştu.", step="training_failed")
        return {"error": str(e)}


@shared_task(bind=True, base=ProgressTask)
def train_all_models_task(self, project_id, algorithm_key, dataset_version_id, split_config_id):
    from .models import ModelConfig, ModelRunStatus

    configs = ModelConfig.objects.filter(
        project_id=project_id,
        algorithm=algorithm_key,
        is_active=True
    ).order_by("order")

    total = configs.count()
    if total == 0:
        return {"error": "Aktif config bulunamadı"}

    for idx, config in enumerate(configs, start=1):
        percent = int((idx - 1) / total * 100)
        self.send_progress(project_id, percent, f"{config.name} eğitime hazırlanıyor...", step="batch_prepare")

        train_model_task.delay(config.id, dataset_version_id, split_config_id)

        self.send_progress(project_id, percent + 3, f"{config.name} eğitime alındı.", step="batch_run")

    self.send_progress(project_id, 100, "Tüm modeller sıraya alındı.", step="batch_done")

    return {"ok": True}
