# ml_experiments/trainers/base.py

import abc
from typing import Any, Dict, List, Tuple


class BaseTrainer(abc.ABC):
    """
    Tüm algoritmalar için ortak arayüz.
    """

    @abc.abstractmethod
    def build_estimator(self, hyperparams: Dict[str, Any]):
        """
        Verilen hiperparametrelere göre ilgili model nesnesini oluşturur.
        """
        raise NotImplementedError

    @abc.abstractmethod
    def generate_code_snippet(self, hyperparams: Dict[str, Any]) -> List[str]:
        """
        Modelin nasıl kurulduğuna ve kullanıldığına dair kod satırlarını üretir.
        """
        raise NotImplementedError

    def train_and_predict(
        self,
        estimator,
        X_train,
        y_train,
        X_test,
        y_test,
    ) -> Tuple[Any, Any, Any, Any]:
        """
        Ortak eğitim ve tahmin işlemleri.
        """
        estimator.fit(X_train, y_train)

        y_train_pred = estimator.predict(X_train)
        y_test_pred = estimator.predict(X_test)

        y_train_proba = None
        y_test_proba = None

        # ROC ve logloss için probability veya decision_function
        if hasattr(estimator, "predict_proba"):
            y_train_proba = estimator.predict_proba(X_train)[:, 1]
            y_test_proba = estimator.predict_proba(X_test)[:, 1]

        elif hasattr(estimator, "decision_function"):
            y_train_proba = estimator.decision_function(X_train)
            y_test_proba = estimator.decision_function(X_test)

        return y_train_pred, y_test_pred, y_train_proba, y_test_proba
