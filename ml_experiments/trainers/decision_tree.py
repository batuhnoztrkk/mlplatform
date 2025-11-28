from typing import Any, Dict, List

from sklearn.tree import DecisionTreeClassifier

from .base import BaseTrainer


class DecisionTreeTrainer(BaseTrainer):
    """
    Karar ağacı tabanlı sınıflandırma modelleri için trainer sınıfı.
    Fine / Medium / Coarse / Optimized Tree varyantlarını içerir.
    """

    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "fine",
            "name": "Fine Tree",
            "description": "Daha derin ve daha fazla yapraklı, detaylı karar sınırları olan ağaç.",
            "hyperparameters": {
                "max_depth": None,
                "min_samples_leaf": 1,
                "max_leaf_nodes": None,
            },
            "order": 10,
        },
        {
            "key": "medium",
            "name": "Medium Tree",
            "description": "Derinlik ve yaprak sayısı dengelenmiş karar ağacı.",
            "hyperparameters": {
                "max_depth": 10,
                "min_samples_leaf": 4,
                "max_leaf_nodes": None,
            },
            "order": 20,
        },
        {
            "key": "coarse",
            "name": "Coarse Tree",
            "description": "Daha az ayrım yapan, daha basit ve genelleştirici ağaç.",
            "hyperparameters": {
                "max_depth": 5,
                "min_samples_leaf": 10,
                "max_leaf_nodes": None,
            },
            "order": 30,
        },
        {
            "key": "optimized",
            "name": "Optimized Tree",
            "description": "Daha dikkatli budama ve özellik seçimi içeren ağaç ayarları.",
            "hyperparameters": {
                "max_depth": None,
                "min_samples_leaf": 2,
                "max_features": "sqrt",
                "ccp_alpha": 0.0,
            },
            "order": 40,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        Hiperparametrelere göre DecisionTreeClassifier nesnesi oluşturur.
        """
        params: Dict[str, Any] = {
            "criterion": "gini",
            "max_depth": None,
            "min_samples_split": 2,
            "min_samples_leaf": 1,
            "max_features": None,
            "ccp_alpha": 0.0,
        }
        params.update(hyperparameters or {})
        return DecisionTreeClassifier(**params)

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        return []
