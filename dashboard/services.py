# dashboard/services.py
from typing import Dict, Any, List, Optional

from ml_experiments.models import ModelRun, ModelMetrics


# Buradaki key'ler senin kullandığın algorithm_key değerlerine göre olmalı
ALGORITHMS = [
    # ("linear_regression", "Lineer Regresyon"),
    ("logistic_regression", "Lojistik Regresyon"),
    ("svm", "SVM"),
    ("decision_tree", "Karar Ağaçları"),
    ("random_forest", "Rastgele Ormanlar"),
    ("gradient_boosting", "Gradient Boosting"),
    ("knn", "k-En Yakın Komşu (kNN)"),
    ("neural_network", "Yapay Sinir Ağları"),
]


def _metric_tuple(m: ModelMetrics) -> tuple[float, float, float]:
    """
    İki ModelMetrics nesnesini karşılaştırmak için
    (accuracy, f1, roc_auc) üçlüsü üretir.
    None değerleri 0.0 kabul edilir.
    """
    acc = float(getattr(m, "accuracy", 0.0) or 0.0)
    f1 = float(getattr(m, "f1_score", 0.0) or 0.0)
    roc = float(getattr(m, "roc_auc", 0.0) or 0.0)
    return acc, f1, roc


def _is_better(candidate: ModelMetrics, current: ModelMetrics) -> bool:
    """
    candidate metrikleri current'tan daha iyiyse True döner.
    Önce accuracy, sonra F1, sonra AUC'e bakar.
    """
    return _metric_tuple(candidate) > _metric_tuple(current)


def build_project_dashboard(project) -> Dict[str, Any]:
    """
    Verilen proje için dashboard verisini hazırlar.

    Dönen sözlük yapısı:
    {
        "per_algorithm": [
            {
                "algorithm_key": "...",
                "algorithm_label": "...",
                "run": ModelRun | None,
                "metrics": ModelMetrics | None,
                "artifacts": ModelArtifacts | None,
            },
            ...
        ],
        "global_best": aynı yapıdan tek bir sözlük veya None
    }
    """
    # Buradaki filtreleri kendi ModelRun alanlarına göre uyarlayabilirsin.
    # Örn. status alanın yoksa filter(project=project) yeter.
    runs = (
        ModelRun.objects.filter(config__project=project)
        .select_related("config")
        .prefetch_related("metrics", "artifacts")
    )

    # Her algoritma için en iyi run'ı tutacağımız yapı
    best_by_key: Dict[str, Dict[str, Any]] = {}

    for run in runs:
        # ModelConfig üzerinde algoritmayı temsil eden alan
        config = run.config
        algo_key = config.algorithm
        if not algo_key:
            continue

        # Sadece test scope metriklerine bakıyoruz
        test_metrics_qs = run.metrics.filter(scope="TEST")
        test_metrics: Optional[ModelMetrics] = test_metrics_qs.first()
        if not test_metrics or getattr(test_metrics, "accuracy", None) is None:
            continue

        current = best_by_key.get(algo_key)
        if current is None or _is_better(test_metrics, current["metrics"]):
            best_by_key[algo_key] = {
                "run": run,
                "metrics": test_metrics,
                "artifacts": getattr(run, "artifacts", None),
            }

    per_algorithm: List[Dict[str, Any]] = []
    global_best: Optional[Dict[str, Any]] = None

    for key, label in ALGORITHMS:
        item: Dict[str, Any] = {
            "algorithm_key": key,
            "algorithm_label": label,
            "run": None,
            "metrics": None,
            "artifacts": None,
        }
        if key in best_by_key:
            data = best_by_key[key]
            item.update(data)
            if global_best is None or _is_better(item["metrics"], global_best["metrics"]):
                global_best = item

        per_algorithm.append(item)

    return {
        "per_algorithm": per_algorithm,
        "global_best": global_best,
    }
