import abc
import joblib
import os
import numpy as np
import pandas as pd
from typing import Any, Dict, List, Tuple

from django.conf import settings

from ml_experiments.models import (
    ModelRun,
    ModelMetrics,
    MetricScope,
    ModelArtifacts,
)

from sklearn.metrics import (
    confusion_matrix,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    cohen_kappa_score,
    roc_auc_score,
    balanced_accuracy_score,
    log_loss,
)

import sys
from django.core.files.base import ContentFile
import io

import matplotlib
matplotlib.use("Agg")  # Sunucu ortamı için
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve, auc
from io import BytesIO

class BaseTrainer(abc.ABC):
    """
    Tüm algoritmalar için ortak eğitim işleyişi.
    """

    @abc.abstractmethod
    def build_estimator(self, hyperparams: Dict[str, Any]):
        raise NotImplementedError

    def generate_code_snippet(self, hyperparams: Dict[str, Any]) -> List[str]:
        """
        Varsayılan olarak trainer sınıfının bulunduğu .py dosyasını okuyup
        satır satır döndürür. Öğrenciler bu dosyadan tüm kodu görebilir.
        """
        module = sys.modules.get(self.__class__.__module__)
        file_path = getattr(module, "__file__", None) if module else None
        if not file_path:
            return []

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except OSError:
            return []

        return [line.rstrip("\n") for line in lines]

    # ==========================================================
    # Ortak eğitim + tahmin metodu
    # ==========================================================
    def train_and_predict(
        self,
        estimator,
        X_train,
        y_train,
        X_test,
        y_test,
    ):
        estimator.fit(X_train, y_train)

        y_train_pred = estimator.predict(X_train)
        y_test_pred = estimator.predict(X_test)

        y_train_proba = None
        y_test_proba = None

        if hasattr(estimator, "predict_proba"):
            y_train_proba = estimator.predict_proba(X_train)[:, 1]
            y_test_proba = estimator.predict_proba(X_test)[:, 1]

        elif hasattr(estimator, "decision_function"):
            y_train_proba = estimator.decision_function(X_train)
            y_test_proba = estimator.decision_function(X_test)

        return (
            y_train_pred,
            y_test_pred,
            y_train_proba,
            y_test_proba,
        )

    # ==========================================================
    # ANA TRAIN METODU (Celery task'in çağırdığı)
    # ==========================================================
    def train(self, run: ModelRun, progress_callback=None):

        project_id = run.config.project.id

        # -------------------------------------------------------
        # 1) Train/Test CSV'lerini yükle
        # -------------------------------------------------------
        split = run.split_config

        train_path = split.train_file.path
        test_path = split.test_file.path

        if progress_callback:
            progress_callback(project_id, 10, "Train/Test verisi yükleniyor...", step="load_data")

        df_train = pd.read_csv(train_path)
        df_test = pd.read_csv(test_path)

        # Son sütun label olarak varsayıyoruz
        y_train = df_train.iloc[:, -1].values
        y_test = df_test.iloc[:, -1].values

        X_train = df_train.iloc[:, :-1].values
        X_test = df_test.iloc[:, :-1].values

        # -------------------------------------------------------
        # 2) Model oluştur
        # -------------------------------------------------------
        if progress_callback:
            progress_callback(project_id, 30, "Model oluşturuluyor...", step="build_model")

        estimator = self.build_estimator(run.config.hyperparameters)

        # -------------------------------------------------------
        # 3) Eğitim
        # -------------------------------------------------------
        if progress_callback:
            progress_callback(project_id, 60, "Model eğitiliyor...", step="fit")

        (
            y_train_pred,
            y_test_pred,
            y_train_proba,
            y_test_proba,
        ) = self.train_and_predict(estimator, X_train, y_train, X_test, y_test)

        # -------------------------------------------------------
        # 4) METRİKLERİ KAYDET
        # -------------------------------------------------------
        if progress_callback:
            progress_callback(project_id, 80, "Metrikler hesaplanıyor...", step="metrics")

        self._save_metrics(
            run,
            y_train,
            y_train_pred,
            y_train_proba,
            scope=MetricScope.TRAIN,
        )

        self._save_metrics(
            run,
            y_test,
            y_test_pred,
            y_test_proba,
            scope=MetricScope.TEST,
        )

        # -------------------------------------------------------
        # 5) MODELİ DİSKTE SAKLA
        # -------------------------------------------------------
        if progress_callback:
            progress_callback(project_id, 90, "Model kaydediliyor...", step="save_model")

        artifacts = ModelArtifacts.objects.create(run=run)

        model_path = os.path.join(settings.MEDIA_ROOT, f"model_{run.id}.joblib")
        joblib.dump(estimator, model_path)
        artifacts.model_file.name = f"model_{run.id}.joblib"
        artifacts.save()

        # -------------------------------------------------------
        # 6) Kod paneli için kod satırlarını kaydet
        # -------------------------------------------------------
        artifacts.code_snippet = self.generate_code_snippet(run.config.hyperparameters)
        artifacts.save()

        if progress_callback:
            progress_callback(project_id, 100, "Tamamlandı", step="done")

        return True

    def generate_roc_curve(self, y_true, y_proba):
        """ROC eğrisi PNG dosyasını bytes olarak döndürür."""
        fpr, tpr, _ = roc_curve(y_true, y_proba)
        roc_auc = auc(fpr, tpr)

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.plot(fpr, tpr, linewidth=2, label=f"AUC = {roc_auc:.3f}")
        ax.plot([0, 1], [0, 1], linestyle="--", color="gray")
        ax.set_title("ROC Curve")
        ax.set_xlabel("False Positive Rate")
        ax.set_ylabel("True Positive Rate")
        ax.legend(loc="lower right")
        ax.grid(alpha=0.3)

        # PNG byte dönüştürme
        buffer = BytesIO()
        plt.tight_layout()
        fig.savefig(buffer, format="png")
        plt.close(fig)
        buffer.seek(0)
        return buffer.getvalue()

    def generate_confusion_matrix(self, y_true, y_pred):

        cm = confusion_matrix(y_true, y_pred)
        labels = ["0", "1"]

        fig, ax = plt.subplots(figsize=(4,4))
        ax.imshow(cm, cmap="Blues")

        ax.set_xticks(np.arange(len(labels)))
        ax.set_yticks(np.arange(len(labels)))
        ax.set_xticklabels(labels)
        ax.set_yticklabels(labels)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")

        for i in range(len(labels)):
            for j in range(len(labels)):
                ax.text(j, i, cm[i, j], ha="center", va="center", color="black")

        buf = io.BytesIO()
        plt.tight_layout()
        plt.savefig(buf, format="png")
        plt.close(fig)
        return buf.getvalue()

    # ==========================================================
    # METRİKLERİ TEK YERDE HESAPLAYAN YARDIMCI
    # ==========================================================
    def _save_metrics(
        self,
        run,
        y_true,
        y_pred,
        y_proba,
        scope,
    ):
        tn = fp = fn = tp = 0

        try:
            cm = confusion_matrix(y_true, y_pred)
            if cm.shape == (2, 2):
                tn, fp, fn, tp = cm.ravel()
        except:
            pass

        metrics = ModelMetrics.objects.create(
            run=run,
            scope=scope,
            tn=tn,
            fp=fp,
            fn=fn,
            tp=tp,
            accuracy=accuracy_score(y_true, y_pred),
            precision=precision_score(y_true, y_pred, zero_division=0),
            recall=recall_score(y_true, y_pred, zero_division=0),
            specificity=(tn / (tn + fp)) if (tn + fp) > 0 else None,
            f1_score=f1_score(y_true, y_pred, zero_division=0),
            kappa=cohen_kappa_score(y_true, y_pred),
            balanced_accuracy=balanced_accuracy_score(y_true, y_pred),
            roc_auc=roc_auc_score(y_true, y_proba) if y_proba is not None else None,
            log_loss=log_loss(y_true, y_proba) if y_proba is not None else None,
        )

        # ROC grafiğini kaydet
        if y_proba is not None:
            png_bytes = self.generate_roc_curve(y_true, y_proba)
            metrics.roc_curve.save(
                f"roc_train_{run.id}.png",
                ContentFile(png_bytes),
                save=True
            )
        
        if y_pred is not None:
            cm_png = self.generate_confusion_matrix(y_true, y_pred)
            metrics.confusion_matrix_img.save(
                f"cm_{run.id}_{scope}.png",
                ContentFile(cm_png),
                save=True
            )

        return metrics
