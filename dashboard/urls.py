# dashboard/urls.py
from django.urls import path
from .views import DashboardView

app_name = "dashboard"

urlpatterns = [
    path("<slug:slug>/", DashboardView.as_view(), name="dashboard"),
]
