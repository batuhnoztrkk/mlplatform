from django.urls import path
from .views import PanelView, ProjectDetailView, ProjectCreateView

app_name = "projects"

urlpatterns = [
    path("panel/", PanelView.as_view(), name="panel"),
    path("create/", ProjectCreateView.as_view(), name="create"),  # ÖNCE BU
    path("<slug:slug>/", ProjectDetailView.as_view(), name="detail"),  # SONRA SLUG
]