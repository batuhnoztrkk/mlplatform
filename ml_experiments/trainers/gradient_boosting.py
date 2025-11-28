from typing import Any, Dict, List

from sklearn.ensemble import AdaBoostClassifier, GradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier

from .base import BaseTrainer


class GradientBoostingTrainer(BaseTrainer):
    """
    Boosted trees tabanlı sınıflandırma modelleri için trainer sınıfı.
    AdaBoost ve LogitBoost benzeri Gradient Boosting varyantları içerir.
    """

    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "adaboost_default",
            "name": "Boosted Trees (AdaBoost)",
            "description": "Karar kütükleri ile AdaBoost tabanlı ensemble modeli.",
            "hyperparameters": {
                "boosting_type": "adaboost",
                "n_estimators": 100,
                "learning_rate": 0.1,
                "base_max_depth": 1,
            },
            "order": 10,
        },
        {
            "key": "logitboost_default",
            "name": "Boosted Trees (LogitBoost)",
            "description": "Lojistik kayıp ile Gradient Boosting tabanlı ensemble modeli.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 100,
                "learning_rate": 0.1,
                "max_depth": 3,
            },
            "order": 20,
        },
        {
            "key": "lr_low",
            "name": "Boosted Trees (Learning Rate = Low)",
            "description": "Düşük öğrenme oranı ile daha fazla iterasyon gerektiren model.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 100,
                "learning_rate": 0.01,
                "max_depth": 3,
            },
            "order": 30,
        },
        {
            "key": "lr_medium",
            "name": "Boosted Trees (Learning Rate = Medium)",
            "description": "Orta seviyede öğrenme oranı ile dengeli model.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 100,
                "learning_rate": 0.1,
                "max_depth": 3,
            },
            "order": 40,
        },
        {
            "key": "lr_high",
            "name": "Boosted Trees (Learning Rate = High)",
            "description": "Daha yüksek öğrenme oranı ile daha hızlı uyum sağlayan model.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 100,
                "learning_rate": 0.3,
                "max_depth": 3,
            },
            "order": 50,
        },
        {
            "key": "cycles_30",
            "name": "Boosted Trees (NumLearningCycles = 30)",
            "description": "Daha az iterasyonlu, daha hafif ensemble modeli.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 30,
                "learning_rate": 0.1,
                "max_depth": 3,
            },
            "order": 60,
        },
        {
            "key": "cycles_300",
            "name": "Boosted Trees (NumLearningCycles = 300)",
            "description": "Daha çok iterasyonlu, daha güçlü ensemble modeli.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 300,
                "learning_rate": 0.1,
                "max_depth": 3,
            },
            "order": 70,
        },
        {
            "key": "max_splits_low",
            "name": "Boosted Trees (MaxNumSplits = Düşük)",
            "description": "Daha sığ ağaçlar ile çalışan boosting modeli.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 100,
                "learning_rate": 0.1,
                "max_depth": 2,
            },
            "order": 80,
        },
        {
            "key": "max_splits_high",
            "name": "Boosted Trees (MaxNumSplits = Yüksek)",
            "description": "Daha derin ağaçlar ile çalışan boosting modeli.",
            "hyperparameters": {
                "boosting_type": "gradient",
                "n_estimators": 100,
                "learning_rate": 0.1,
                "max_depth": 5,
            },
            "order": 90,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        boosting_type alanına göre AdaBoost veya GradientBoostingClassifier nesnesi oluşturur.
        """
        hp = dict(hyperparameters or {})
        boosting_type = hp.pop("boosting_type", "gradient")

        if boosting_type == "adaboost":
            n_estimators = hp.pop("n_estimators", 100)
            learning_rate = hp.pop("learning_rate", 0.1)
            base_max_depth = hp.pop("base_max_depth", 1)
            base_estimator = DecisionTreeClassifier(max_depth=base_max_depth)
            return AdaBoostClassifier(
                estimator=base_estimator,
                n_estimators=n_estimators,
                learning_rate=learning_rate,
                **hp,
            )

        # Varsayılan: Gradient Boosting (LogitBoost benzeri)
        params: Dict[str, Any] = {
            "n_estimators": hp.pop("n_estimators", 100),
            "learning_rate": hp.pop("learning_rate", 0.1),
            "max_depth": hp.pop("max_depth", 3),
        }
        params.update(hp)
        return GradientBoostingClassifier(**params)

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        return []
