from typing import Any, Dict, List

from sklearn.ensemble import RandomForestClassifier

from .base import BaseTrainer


class RandomForestTrainer(BaseTrainer):
    """
    Rastgele orman / bagged trees modelleri için trainer sınıfı.
    Bagged Trees ve optimize edilmiş random forest varyantlarını içerir.
    """

    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "bagged_100",
            "name": "Bagged Trees (100 Trees)",
            "description": "100 ağaçlı, standart bagging tabanlı orman modeli.",
            "hyperparameters": {
                "n_estimators": 100,
                "max_depth": None,
                "max_features": "sqrt",
                "bootstrap": True,
            },
            "order": 10,
        },
        {
            "key": "bagged_200",
            "name": "Bagged Trees (200 Trees)",
            "description": "200 ağaçlı, daha güçlü orman modeli.",
            "hyperparameters": {
                "n_estimators": 200,
                "max_depth": None,
                "max_features": "sqrt",
                "bootstrap": True,
            },
            "order": 20,
        },
        {
            "key": "bagged_low_splits",
            "name": "Bagged Trees (MaxNumSplits = Düşük)",
            "description": "Daha az bölünme ile daha basit ağaçlardan oluşan orman.",
            "hyperparameters": {
                "n_estimators": 100,
                "max_depth": 5,
                "max_features": "sqrt",
                "bootstrap": True,
            },
            "order": 30,
        },
        {
            "key": "bagged_medium_splits",
            "name": "Bagged Trees (MaxNumSplits = Orta)",
            "description": "Orta derinlikte ağaçlardan oluşan orman.",
            "hyperparameters": {
                "n_estimators": 100,
                "max_depth": 10,
                "max_features": "sqrt",
                "bootstrap": True,
            },
            "order": 40,
        },
        {
            "key": "bagged_high_splits",
            "name": "Bagged Trees (MaxNumSplits = Yüksek)",
            "description": "Daha derin ağaçlardan oluşan orman.",
            "hyperparameters": {
                "n_estimators": 100,
                "max_depth": None,
                "max_features": "sqrt",
                "bootstrap": True,
            },
            "order": 50,
        },
        {
            "key": "optimized",
            "name": "Random Forest (Optimized)",
            "description": "Daha dikkatli seçilmiş derinlik, özellik ve yaprak ayarlarına sahip orman.",
            "hyperparameters": {
                "n_estimators": 200,
                "max_depth": None,
                "min_samples_leaf": 2,
                "max_features": "sqrt",
                "bootstrap": True,
            },
            "order": 60,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        Hiperparametrelere göre RandomForestClassifier nesnesi oluşturur.
        """
        params: Dict[str, Any] = {
            "n_estimators": 100,
            "criterion": "gini",
            "max_depth": None,
            "min_samples_split": 2,
            "min_samples_leaf": 1,
            "max_features": "sqrt",
            "bootstrap": True,
            "n_jobs": -1,
        }
        params.update(hyperparameters or {})
        return RandomForestClassifier(**params)

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        return []
