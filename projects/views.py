from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, get_object_or_404
from django.views.generic import TemplateView, View
from django.contrib import messages

from .models import Project


class PanelView(LoginRequiredMixin, TemplateView):
    """
    Kullanıcının projelerini listelediği ana panel sayfası.
    """
    template_name = "projects/panel.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["projects"] = Project.objects.filter(owner=self.request.user)
        return context


class ProjectCreateView(LoginRequiredMixin, View):
    """
    Yeni proje oluşturma akışı.
    Form POST edildiğinde proje oluşturulur ve detay sayfasına yönlendirilir.
    """
    def get(self, request, *args, **kwargs):
        return redirect("projects:panel")

    def post(self, request, *args, **kwargs):
        project_name = request.POST.get("project_name")

        if not project_name:
            messages.error(request, "Proje adı boş olamaz.")
            return redirect("projects:panel")

        project = Project.objects.create(
            owner=request.user,
            name=project_name
        )

        messages.success(request, f"'{project.name}' projesi oluşturuldu.")
        return redirect("projects:detail", slug=project.slug)


class ProjectDetailView(LoginRequiredMixin, TemplateView):
    """
    Proje detay sayfası. Solda sidebar, sağda veri seti ve model sekmeleri bulunacak.
    """
    template_name = "projects/detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        slug = self.kwargs.get("slug")
        project = get_object_or_404(Project, slug=slug, owner=self.request.user)

        context["project"] = project
        return context
