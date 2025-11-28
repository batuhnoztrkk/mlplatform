from typing import Any, Dict, List

from sklearn.neighbors import KNeighborsClassifier

from .base import BaseTrainer


class KNNTrainer(BaseTrainer):
    """
    k-En Yakın Komşu algoritması için trainer sınıfı.
    Matlab'teki Fine/Medium/Coarse, Cosine, Cubic, Weighted KNN preset'lerini içerir.
    """

    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "fine",
            "name": "Fine KNN",
            "description": "Küçük k değeri ile daha hassas, daha detaylı karar sınırı.",
            "hyperparameters": {
                "n_neighbors": 1,
                "weights": "uniform",
                "metric": "minkowski",
                "p": 2,
            },
            "order": 10,
        },
        {
            "key": "medium",
            "name": "Medium KNN",
            "description": "Orta büyüklükte k ile dengeli KNN modeli.",
            "hyperparameters": {
                "n_neighbors": 10,
                "weights": "uniform",
                "metric": "minkowski",
                "p": 2,
            },
            "order": 20,
        },
        {
            "key": "coarse",
            "name": "Coarse KNN",
            "description": "Daha büyük k değeri ile daha yumuşak karar sınırları.",
            "hyperparameters": {
                "n_neighbors": 100,
                "weights": "uniform",
                "metric": "minkowski",
                "p": 2,
            },
            "order": 30,
        },
        {
            "key": "cosine",
            "name": "Cosine KNN",
            "description": "Cosine uzaklığı ile KNN modeli.",
            "hyperparameters": {
                "n_neighbors": 10,
                "weights": "uniform",
                "metric": "cosine",
            },
            "order": 40,
        },
        {
            "key": "cubic",
            "name": "Cubic KNN",
            "description": "Minkowski p=3 ile KNN modeli.",
            "hyperparameters": {
                "n_neighbors": 10,
                "weights": "uniform",
                "metric": "minkowski",
                "p": 3,
            },
            "order": 50,
        },
        {
            "key": "weighted",
            "name": "Weighted KNN",
            "description": "Mesafeye göre ağırlıklandırılmış KNN modeli.",
            "hyperparameters": {
                "n_neighbors": 10,
                "weights": "distance",
                "metric": "minkowski",
                "p": 2,
            },
            "order": 60,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        Hiperparametrelere göre KNeighborsClassifier nesnesi oluşturur.
        """
        params: Dict[str, Any] = {
            "n_neighbors": 5,
            "weights": "uniform",
            "metric": "minkowski",
            "p": 2,
        }
        params.update(hyperparameters or {})
        return KNeighborsClassifier(**params)

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        """
        Kod snippet üretimi tasks.py içinde dosya bazlı yapıldığı için
        burada ayrıca bir işlem yapılmıyor.
        """
        return []
