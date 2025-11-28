from django.urls import path

from . import views

app_name = "projects"

urlpatterns = [
    path("panel/", views.PanelView.as_view(), name="panel"),
]
