# dashboard/views.py
from django.shortcuts import get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from projects.models import Project
from .services import build_project_dashboard


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "projects/detail.html"
    def get_context_data(self, **kwargs):
        slug = self.kwargs.get("slug")
        project = get_object_or_404(Project, slug=slug)
        dashboard_data = build_project_dashboard(project)

        context = {
            "project": project,
            "algorithm_key": None,
            "active_tab": "dashboard",
            "dashboard": dashboard_data,
        }
        return context
