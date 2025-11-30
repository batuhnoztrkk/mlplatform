from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, get_object_or_404
from django.views.generic import TemplateView, View
from django.contrib import messages

from .models import Project
from datasets.models import (
    Dataset,
    DatasetSummary,
    LabelConfig,
    PreprocessingConfig,
    FeatureEngineeringConfig,
    SplitConfig,
    ColumnSelectionConfig,
)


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

        dataset = getattr(project, "dataset", None)
        context["dataset"] = dataset

        active_version = None
        dataset_summary = None
        label_config = None
        preprocessing_config = None
        feature_config = None
        split_config = None
        feature_summary = None
        column_config = None
        suggested_text_columns: list[str] = []

        if dataset:
            active_version = dataset.versions.filter(is_active=True).first()
            if active_version:
                # Summary
                try:
                    dataset_summary = active_version.summary
                except DatasetSummary.DoesNotExist:
                    dataset_summary = None

                # LabelConfig
                try:
                    label_config = active_version.label_config
                except LabelConfig.DoesNotExist:
                    label_config = None

                # PreprocessingConfig
                try:
                    preprocessing_config = active_version.preprocessing_config
                except PreprocessingConfig.DoesNotExist:
                    preprocessing_config = None
                
                # FeatureEngineeringConfig
                try:
                    feature_config = active_version.feature_config
                except FeatureEngineeringConfig.DoesNotExist:
                    feature_config = None

                # SplitConfig
                try:
                    split_config = active_version.split_config
                except SplitConfig.DoesNotExist:
                    split_config = None
                
                try:
                    column_config = active_version.column_config
                except ColumnSelectionConfig.DoesNotExist:
                    column_config = None
                
                try:
                    print(f"🔎 {active_version.feature_summary=}")
                    feature_summary = active_version.feature_summary
                except:
                    feature_summary = None


                # Basit metinsel sütun önerisi: ilk satırdan string olan kolonlar
                if dataset_summary and dataset_summary.preview_sample:
                    first_row = dataset_summary.preview_sample[0]
                    for col in dataset_summary.preview_columns:
                        value = first_row.get(col)
                        if isinstance(value, str):
                            suggested_text_columns.append(col)
                
                columns = []
                for col in dataset_summary.preview_columns:
                    columns.append({
                        "name": col,
                        "is_label": (label_config and label_config.label_column == col)
                    })

                context["columns"] = columns

        context["active_dataset_version"] = active_version
        context["dataset_summary"] = dataset_summary
        context["label_config"] = label_config
        context["preprocessing_config"] = preprocessing_config
        context["feature_config"] = feature_config
        context["split_config"] = split_config
        context["suggested_text_columns"] = suggested_text_columns
        context["url"] = "dataset"
        context["feature_summary"] = feature_summary
        context["column_config"] = column_config

        # Algoritma sekmelerini kilitlemek için bayrak
        context["dataset_ready_for_models"] = (
            bool(label_config and label_config.is_applied and split_config)
        )

        return context