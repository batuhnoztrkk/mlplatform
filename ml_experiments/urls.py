from django.urls import path
from .views import (
    algorithm_detail,
    api_train_all_models,
    api_train_single_model,
)

app_name = "ml_experiments"

urlpatterns = [
    # Algoritma sayfası
    path(
        "<slug:project_slug>/algorithm/<str:algorithm_key>/",
        algorithm_detail,
        name="algorithm_detail",
    ),

    # Tüm modelleri eğit
    path(
        "<slug:project_slug>/algorithm/<str:algorithm_key>/train-all/",
        api_train_all_models,
        name="api_train_all",
    ),

    # Tek modeli eğit
    path(
        "train/<int:config_id>/",
        api_train_single_model,
        name="api_train_single",
    ),
]
