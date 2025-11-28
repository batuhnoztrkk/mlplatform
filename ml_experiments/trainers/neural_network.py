from typing import Any, Dict, List

from sklearn.neural_network import MLPClassifier

from .base import BaseTrainer


class NeuralNetworkTrainer(BaseTrainer):
    """
    Çok katmanlı algılayıcı tabanlı sınıflandırma modelleri için trainer sınıfı.
    Narrow / Medium / Wide ve farklı aktivasyon fonksiyonlu ağ varyantlarını içerir.
    """

    PRESETS: List[Dict[str, Any]] = [
        {
            "key": "narrow",
            "name": "Narrow Neural Network (Hidden Size = 10)",
            "description": "Tek gizli katmanda 10 nöron içeren dar ağ yapısı.",
            "hyperparameters": {
                "hidden_layer_sizes": (10,),
                "activation": "relu",
                "solver": "adam",
                "alpha": 0.0001,
                "max_iter": 300,
            },
            "order": 10,
        },
        {
            "key": "medium",
            "name": "Medium Neural Network (Hidden Size = 25)",
            "description": "Tek gizli katmanda 25 nöron içeren orta genişlikte ağ.",
            "hyperparameters": {
                "hidden_layer_sizes": (25,),
                "activation": "relu",
                "solver": "adam",
                "alpha": 0.0001,
                "max_iter": 300,
            },
            "order": 20,
        },
        {
            "key": "wide",
            "name": "Wide Neural Network (Hidden Size = 50)",
            "description": "Tek gizli katmanda 50 nöron içeren daha geniş ağ.",
            "hyperparameters": {
                "hidden_layer_sizes": (50,),
                "activation": "relu",
                "solver": "adam",
                "alpha": 0.0001,
                "max_iter": 300,
            },
            "order": 30,
        },
        {
            "key": "tanh_activation",
            "name": "Neural Network (Activation = tanh)",
            "description": "tanh aktivasyon fonksiyonu kullanan ağ yapısı.",
            "hyperparameters": {
                "hidden_layer_sizes": (25,),
                "activation": "tanh",
                "solver": "adam",
                "alpha": 0.0001,
                "max_iter": 300,
            },
            "order": 40,
        },
        {
            "key": "relu_activation",
            "name": "Neural Network (Activation = ReLU)",
            "description": "ReLU aktivasyon fonksiyonu kullanan ağ yapısı.",
            "hyperparameters": {
                "hidden_layer_sizes": (25,),
                "activation": "relu",
                "solver": "adam",
                "alpha": 0.0001,
                "max_iter": 300,
            },
            "order": 50,
        },
        {
            "key": "optimized",
            "name": "Neural Network (Optimized hyperparameters)",
            "description": "Daha karmaşık gizli katman ve düzenlileştirme ayarları içeren ağ.",
            "hyperparameters": {
                "hidden_layer_sizes": (50, 25),
                "activation": "relu",
                "solver": "adam",
                "alpha": 0.001,
                "learning_rate_init": 0.001,
                "max_iter": 400,
            },
            "order": 60,
        },
    ]

    def build_estimator(self, hyperparameters: Dict[str, Any]):
        """
        Hiperparametrelere göre MLPClassifier nesnesi oluşturur.
        """
        params: Dict[str, Any] = {
            "hidden_layer_sizes": (25,),
            "activation": "relu",
            "solver": "adam",
            "alpha": 0.0001,
            "learning_rate_init": 0.001,
            "max_iter": 300,
        }
        params.update(hyperparameters or {})
        return MLPClassifier(**params)

    def generate_code_snippet(self, hyperparameters: Dict[str, Any]):
        return []
