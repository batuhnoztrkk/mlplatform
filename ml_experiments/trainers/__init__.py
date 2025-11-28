# ml_experiments/trainers/__init__.py

from .base import BaseTrainer
from .linear_regression import LinearRegressionTrainer
from .logistic_regression import LogisticRegressionTrainer
from .svm import SVMTrainer
from .knn import KNNTrainer
from .decision_tree import DecisionTreeTrainer
from .random_forest import RandomForestTrainer
from .gradient_boosting import GradientBoostingTrainer
from .neural_network import NeuralNetworkTrainer

# XGBoost / LightGBM / CatBoost için kütüphaneler eklendikten sonra
# bu trainer'lar da ayrı dosyalarda tanımlanabilir.
try:
    from .xgboost_trainer import XGBoostTrainer  # type: ignore
except ImportError:
    XGBoostTrainer = None

try:
    from .lightgbm_trainer import LightGBMTrainer  # type: ignore
except ImportError:
    LightGBMTrainer = None

try:
    from .catboost_trainer import CatBoostTrainer  # type: ignore
except ImportError:
    CatBoostTrainer = None


TRAINER_REGISTRY = {
    "linear_regression": LinearRegressionTrainer(),
    "logistic_regression": LogisticRegressionTrainer(),
    "svm": SVMTrainer(),
    "knn": KNNTrainer(),
    "decision_tree": DecisionTreeTrainer(),
    "random_forest": RandomForestTrainer(),
    "gradient_boosting": GradientBoostingTrainer(),
    "neural_network": NeuralNetworkTrainer(),
}

if XGBoostTrainer is not None:
    TRAINER_REGISTRY["xgboost"] = XGBoostTrainer()
if LightGBMTrainer is not None:
    TRAINER_REGISTRY["lightgbm"] = LightGBMTrainer()
if CatBoostTrainer is not None:
    TRAINER_REGISTRY["catboost"] = CatBoostTrainer()


def get_trainer(algorithm_key: str) -> BaseTrainer:
    """
    Algoritma enum key'ine göre trainer nesnesini döndürür.
    """
    trainer = TRAINER_REGISTRY.get(algorithm_key)
    if not trainer:
        raise NotImplementedError(f"{algorithm_key} için trainer tanımlı değil.")
    return trainer
