from typing import Any, Dict, List

from sklearn.linear_model import LogisticRegression

from .base import BaseTrainer


class LogisticRegressionTrainer(BaseTrainer):
    """
    Lojistik regresyon algoritması için trainer sınıfı.
    Matlab tarzı alt modeller (preset'ler) bu sınıf üzerinden tanımlanır.
    """

    # Matlab’teki alt modellerle uyumlu preset listesi.
    # Bunlar ModelConfig oluştururken referans alınabilir.
    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "ridge_lbfgs",
            "name": "Logistic Regression (Ridge – L2, Solver = LBFGS)",
            "description": "L2 ceza ve LBFGS çözücüsü ile standart lojistik regresyon.",
            "hyperparameters": {
                "penalty": "l2",
                "solver": "lbfgs",
                "C": 1.0,
                "max_iter": 1000,
            },
            "order": 10,
        },
        {
            "key": "l2_sag",
            "name": "Logistic Regression (L2, Solver = SAG)",
            "description": "Büyük veri kümeleri için stokastik gradyan tabanlı SAG çözücüsü.",
            "hyperparameters": {
                "penalty": "l2",
                "solver": "sag",
                "C": 1.0,
                "max_iter": 2000,
            },
            "order": 20,
        },
        {
            "key": "lasso_l1",
            "name": "Logistic Regression (L1 – Lasso, Solver = liblinear)",
            "description": "L1 ceza ile sparse katsayılar üreten model (liblinear).",
            "hyperparameters": {
                "penalty": "l1",
                "solver": "liblinear",
                "C": 1.0,
                "max_iter": 1000,
            },
            "order": 30,
        },
        {
            "key": "elastic_net",
            "name": "Logistic Regression (Elastic Net)",
            "description": "L1 ve L2 cezasını birleştiren elastic net lojistik regresyon.",
            "hyperparameters": {
                "penalty": "elasticnet",
                "solver": "saga",
                "C": 1.0,
                "l1_ratio": 0.5,
                "max_iter": 2000,
            },
            "order": 40,
        },
        {
            "key": "low_reg",
            "name": "Logistic Regression (Regularization Strength: Low)",
            "description": "Daha zayıf ceza (büyük C) ile lojistik regresyon.",
            "hyperparameters": {
                "penalty": "l2",
                "solver": "lbfgs",
                "C": 10.0,
                "max_iter": 1000,
            },
            "order": 50,
        },
        {
            "key": "medium_reg",
            "name": "Logistic Regression (Regularization Strength: Medium)",
            "description": "Orta seviye ceza (C=1.0) ile lojistik regresyon.",
            "hyperparameters": {
                "penalty": "l2",
                "solver": "lbfgs",
                "C": 1.0,
                "max_iter": 1000,
            },
            "order": 60,
        },
        {
            "key": "high_reg",
            "name": "Logistic Regression (Regularization Strength: High)",
            "description": "Daha güçlü ceza (küçük C) ile lojistik regresyon.",
            "hyperparameters": {
                "penalty": "l2",
                "solver": "lbfgs",
                "C": 0.1,
                "max_iter": 1000,
            },
            "order": 70,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        ModelConfig.hyperparameters içeriğine göre LogisticRegression nesnesi oluşturur.
        """
        params: Dict[str, Any] = {
            "penalty": "l2",
            "C": 1.0,
            "solver": "lbfgs",
            "max_iter": 1000,
            "n_jobs": None,
        }
        params.update(hyperparameters or {})
        return LogisticRegression(**params)

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        """
        Kod snippet mantığı trainer dosyasının tamamını okumaya taşındığı için
        burada ek bir üretim yapılmıyor. tasks.py dosyası direkt bu dosyanın
        içeriğini ModelArtifacts.code_snippet alanına yazıyor.
        """
        return []
