from typing import Any, Dict, List

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from .base import BaseTrainer


class SVMTrainer(BaseTrainer):
    """
    SVM tabanlı sınıflandırma modelleri için trainer sınıfı.
    Matlab Classification Learner'daki Linear / Gaussian / Polynomial varyantlarına benzer preset'ler içerir.
    """

    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "linear",
            "name": "Linear SVM",
            "description": "Doğrusal çekirdekli SVM modeli.",
            "hyperparameters": {
                "kernel": "linear",
                "C": 1.0,
                "use_scaler": False,
            },
            "order": 10,
        },
        {
            "key": "linear_auto_scale",
            "name": "Linear SVM (Auto Scale)",
            "description": "Doğrusal çekirdekli, giriş özellikleri otomatik ölçeklenmiş SVM modeli.",
            "hyperparameters": {
                "kernel": "linear",
                "C": 1.0,
                "use_scaler": True,
            },
            "order": 20,
        },
        {
            "key": "quadratic",
            "name": "Quadratic SVM",
            "description": "İkinci dereceden polinom çekirdekli SVM modeli.",
            "hyperparameters": {
                "kernel": "poly",
                "degree": 2,
                "C": 1.0,
                "gamma": "scale",
                "use_scaler": True,
            },
            "order": 30,
        },
        {
            "key": "cubic",
            "name": "Cubic SVM",
            "description": "Üçüncü dereceden polinom çekirdekli SVM modeli.",
            "hyperparameters": {
                "kernel": "poly",
                "degree": 3,
                "C": 1.0,
                "gamma": "scale",
                "use_scaler": True,
            },
            "order": 40,
        },
        {
            "key": "fine_gaussian",
            "name": "Fine Gaussian SVM",
            "description": "Daha ince karar sınırları için daha büyük gamma ile Gaussian çekirdek.",
            "hyperparameters": {
                "kernel": "rbf",
                "C": 1.0,
                "gamma": 2.0,
                "use_scaler": True,
            },
            "order": 50,
        },
        {
            "key": "medium_gaussian",
            "name": "Medium Gaussian SVM",
            "description": "Orta seviye gamma ile Gaussian çekirdek.",
            "hyperparameters": {
                "kernel": "rbf",
                "C": 1.0,
                "gamma": 0.5,
                "use_scaler": True,
            },
            "order": 60,
        },
        {
            "key": "coarse_gaussian",
            "name": "Coarse Gaussian SVM",
            "description": "Daha geniş karar sınırları için daha küçük gamma ile Gaussian çekirdek.",
            "hyperparameters": {
                "kernel": "rbf",
                "C": 1.0,
                "gamma": 0.1,
                "use_scaler": True,
            },
            "order": 70,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        Hiperparametrelere göre SVC veya StandardScaler+SVC pipeline'ı oluşturur.
        """
        hp = dict(hyperparameters or {})
        use_scaler = bool(hp.pop("use_scaler", True))

        params: Dict[str, Any] = {
            "C": 1.0,
            "kernel": "rbf",
            "degree": 3,
            "gamma": "scale",
            "probability": True,
        }
        params.update(hp)

        svm = SVC(**params)

        if use_scaler:
            return Pipeline(
                [
                    ("scaler", StandardScaler()),
                    ("svm", svm),
                ]
            )

        return svm

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        """
        Kod gösterimi dosya okuma ile yapıldığı için burada ek bir üretim yapılmaz.
        """
        return []
