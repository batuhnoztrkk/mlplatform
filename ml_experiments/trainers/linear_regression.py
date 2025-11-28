from typing import Any, Dict, List

from sklearn.linear_model import LinearRegression, Ridge, Lasso, ElasticNet

from .base import BaseTrainer


class LinearRegressionTrainer(BaseTrainer):
    """
    Doğrusal regresyon algoritmaları için trainer sınıfı.
    Matlab'teki Lineer Regresyon preset'lerine benzer alt modeller içerir.
    """

    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "no_regularization",
            "name": "Linear Regression (No Regularization)",
            "description": "Klasik en küçük kareler doğrusal regresyon modeli.",
            "hyperparameters": {
                "model_type": "linear",
            },
            "order": 10,
        },
        {
            "key": "ridge_l2",
            "name": "Linear Regression (Ridge – L2)",
            "description": "L2 ceza ile doğrusal regresyon (Ridge).",
            "hyperparameters": {
                "model_type": "ridge",
                "alpha": 1.0,
            },
            "order": 20,
        },
        {
            "key": "lasso_l1",
            "name": "Linear Regression (Lasso – L1)",
            "description": "L1 ceza ile doğrusal regresyon (Lasso).",
            "hyperparameters": {
                "model_type": "lasso",
                "alpha": 0.001,
            },
            "order": 30,
        },
        {
            "key": "elastic_net",
            "name": "Linear Regression (Elastic Net)",
            "description": "L1 ve L2 cezasını birleştiren doğrusal regresyon.",
            "hyperparameters": {
                "model_type": "elasticnet",
                "alpha": 0.001,
                "l1_ratio": 0.5,
            },
            "order": 40,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        Hiperparametrelere göre LinearRegression/Ridge/Lasso/ElasticNet nesnesi oluşturur.
        """
        hp = dict(hyperparameters or {})
        model_type = hp.pop("model_type", "linear")

        if model_type == "ridge":
            alpha = hp.pop("alpha", 1.0)
            return Ridge(alpha=alpha, **hp)

        if model_type == "lasso":
            alpha = hp.pop("alpha", 0.001)
            return Lasso(alpha=alpha, **hp)

        if model_type == "elasticnet":
            alpha = hp.pop("alpha", 0.001)
            l1_ratio = hp.pop("l1_ratio", 0.5)
            return ElasticNet(alpha=alpha, l1_ratio=l1_ratio, **hp)

        # Varsayılan: cezasız doğrusal regresyon
        return LinearRegression(**hp)

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        """
        Kod snippet üretimi tasks.py içinde dosya bazlı yapıldığı için
        burada ayrıca bir işlem yapılmıyor.
        """
        return []
