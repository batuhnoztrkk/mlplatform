import io
import logging
from typing import Tuple, Any, Dict, List

import pandas as pd
from celery import shared_task
from django.core.files.base import ContentFile

from core.tasks import ProgressTask
from datasets.models import LabelConfig
from .models import (
    ModelRun,
    ModelRunStatus,
    ModelMetrics,
    MetricScope,
    ModelArtifacts,
    ModelConfig,
)
from .trainers import get_trainer

logger = logging.getLogger(__name__)


def load_train_test(run: ModelRun) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series]:
    """
    Verilen ModelRun için SplitConfig üzerinden train/test CSV'lerini okur
    ve LabelConfig bilgisine göre X, y ayrımını yapar.
    """
    split = run.split_config

    if not split.train_file or not split.test_file:
        raise ValueError("Train/Test dosyaları henüz oluşturulmamış görünüyor.")

    df_train = pd.read_csv(split.train_file.path)
    df_test = pd.read_csv(split.test_file.path)

    label_config = LabelConfig.objects.filter(
        dataset_version=run.dataset_version,
        is_applied=True,
    ).first()

    if not label_config:
        raise ValueError("Uygulanmış bir LabelConfig bulunamadı.")

    label_col = label_config.label_column

    if label_col not in df_train.columns or label_col not in df_test.columns:
        raise ValueError(f"Label sütunu ({label_col}) train/test setinde bulunamadı.")

    y_train = df_train[label_col]
    y_test = df_test[label_col]
    X_train = df_train.drop(columns=[label_col])
    X_test = df_test.drop(columns=[label_col])

    return X_train, y_train, X_test, y_test


def compute_metrics(y_true, y_pred, y_proba=None) -> Dict[str, Any]:
    """
    İkili sınıflandırma için temel metrikleri hesaplar.
    """
    from sklearn.metrics import (
        confusion_matrix,
        accuracy_score,
        precision_score,
        recall_score,
        f1_score,
        cohen_kappa_score,
        roc_auc_score,
        log_loss,
        balanced_accuracy_score,
    )

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    if cm.shape != (2, 2):
        tn = fp = fn = tp = 0
    else:
        tn, fp, fn, tp = cm.ravel()

    metrics: Dict[str, Any] = {
        "tp": int(tp),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "specificity": float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0,
        "f1_score": float(f1_score(y_true, y_pred, zero_division=0)),
        "kappa": float(cohen_kappa_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "roc_auc": None,
        "log_loss": None,
    }

    if y_proba is not None:
        try:
            metrics["roc_auc"] = float(roc_auc_score(y_true, y_proba))
        except Exception:
            metrics["roc_auc"] = None
        try:
            metrics["log_loss"] = float(log_loss(y_true, y_proba))
        except Exception:
            metrics["log_loss"] = None

    return metrics


@shared_task(bind=True, base=ProgressTask)
def train_model_task(self, model_run_id: int):
    """
    Tek bir ModelRun için eğitim işlemini gerçekleştirir.
    Trainer yapısı üzerinden ilgili algoritmayı çağırır.
    """
    try:
        run = ModelRun.objects.select_related(
            "config",
            "config__project",
            "dataset_version",
            "split_config",
        ).get(id=model_run_id)
    except ModelRun.DoesNotExist:
        logger.error("ModelRun #%s bulunamadı.", model_run_id)
        return

    project = run.config.project
    project_id = project.id

    # Başlangıç durumu
    self.send_progress(project_id, 5, "Model eğitimi başlatıldı.", step="training")
    run.mark_started()

    try:
        # Trainer nesnesini al
        trainer = get_trainer(run.config.algorithm)

        # Train/Test verilerini yükle
        self.send_progress(project_id, 20, "Train/Test verileri yükleniyor...", step="training")
        X_train, y_train, X_test, y_test = load_train_test(run)

        # Estimator oluştur
        self.send_progress(project_id, 35, "Model nesnesi oluşturuluyor...", step="training")
        estimator = trainer.build_estimator(run.config.hyperparameters)

        # Eğitim ve tahminler
        self.send_progress(project_id, 60, "Model eğitiliyor ve tahminler hesaplanıyor...", step="training")
        y_train_pred, y_test_pred, y_train_proba, y_test_proba = trainer.train_and_predict(
            estimator,
            X_train,
            y_train,
            X_test,
            y_test,
        )

        # Metrikleri hesapla ve kaydet
        self.send_progress(project_id, 80, "Performans metrikleri kaydediliyor...", step="training")

        train_metrics = compute_metrics(y_train, y_train_pred, y_train_proba)
        test_metrics = compute_metrics(y_test, y_test_pred, y_test_proba)

        ModelMetrics.objects.update_or_create(
            run=run,
            scope=MetricScope.TRAIN,
            defaults=train_metrics,
        )
        ModelMetrics.objects.update_or_create(
            run=run,
            scope=MetricScope.TEST,
            defaults=test_metrics,
        )

        artifacts, _ = ModelArtifacts.objects.get_or_create(run=run)

        # Model dosyasını joblib ile kaydet
        try:
            import joblib

            buffer = io.BytesIO()
            joblib.dump(estimator, buffer)
            buffer.seek(0)
            filename = f"model_run_{run.id}.joblib"
            artifacts.model_file.save(filename, ContentFile(buffer.read()), save=True)
        except Exception as e:
            logger.warning("Model dosyası kaydedilirken hata oluştu: %s", e)

        # Kod snippet: trainer dosyasını komple oku ve satır listesi olarak sakla
        try:
            import inspect
            trainer_file_path = inspect.getfile(trainer.__class__)
            with open(trainer_file_path, "r", encoding="utf-8") as f:
                file_lines: List[str] = f.read().splitlines()
            artifacts.code_snippet = file_lines
            artifacts.save(update_fields=["code_snippet"])
        except Exception as e:
            logger.warning("Kod snippet okunurken hata oluştu: %s", e)

        # Başarılı durum
        run.mark_success()
        self.send_progress(project_id, 100, "Model eğitimi tamamlandı.", step="training")

    except Exception as exc:
        logger.exception("train_model_task sırasında hata oluştu.")
        run.mark_failed(str(exc))
        self.send_progress(project_id, 100, "Model eğitimi sırasında hata oluştu.", step="training_error")
        raise


@shared_task(bind=True, base=ProgressTask)
def train_all_models_for_algorithm(
    self,
    project_id: int,
    algorithm: str,
    dataset_version_id: int,
    split_config_id: int,
):
    """
    Belirli bir proje + algoritma için aktif tüm ModelConfig kayıtlarını bulur,
    her biri için bir ModelRun oluşturur ve train_model_task'i kuyruklar.
    """
    configs = ModelConfig.objects.filter(
        project_id=project_id,
        algorithm=algorithm,
        is_active=True,
    ).order_by("order", "id")

    total = configs.count()
    if total == 0:
        self.send_progress(
            project_id,
            100,
            "Bu algoritma için aktif model konfigürasyonu bulunamadı.",
            step="training_all",
        )
        return

    self.send_progress(
        project_id,
        5,
        f"{total} model konfigürasyonu için toplu eğitim başlatılıyor...",
        step="training_all",
    )

    for index, config in enumerate(configs, start=1):
        run = ModelRun.objects.create(
            config=config,
            dataset_version_id=dataset_version_id,
            split_config_id=split_config_id,
            status=ModelRunStatus.PENDING,
        )

        # Asıl eğitim task'i normal worker'lara yollanır
        train_model_task.delay(run.id)

        percent = 5 + int(90 * (index / total))
        self.send_progress(
            project_id,
            percent,
            f"{config.name} için eğitim süreci kuyruklandı.",
            step="training_all",
        )

    self.send_progress(
        project_id,
        100,
        "Tüm model konfigürasyonları için eğitim task'leri kuyruklandı.",
        step="training_all",
    )
