from django.urls import path
from .views import algorithm_detail


app_name = "ml_experiments"

urlpatterns = [
    path(
        "<slug:project_slug>/algorithm/<str:algorithm_key>/",
        algorithm_detail,
        name="algorithm_detail",
    ),
]
