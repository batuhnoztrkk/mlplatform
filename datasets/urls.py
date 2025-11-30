from django.urls import path
from .views import (
    DatasetUploadView,
    LabelConfigUpdateView,
    PreprocessingConfigUpdateView,
    FeatureEngineeringConfigUpdateView,
    SplitConfigUpdateView,
    ColumnConfigUpdateView,
)

app_name = "datasets"

urlpatterns = [
    path("<slug:slug>/dataset/upload/", DatasetUploadView.as_view(), name="upload"),
    path("<slug:slug>/column-config/", ColumnConfigUpdateView.as_view(), name="column_config"),  
    path("<slug:slug>/dataset/label-config/", LabelConfigUpdateView.as_view(), name="label_config"),
    path("<slug:slug>/dataset/preprocessing/", PreprocessingConfigUpdateView.as_view(), name="preprocessing_config"),
    path("<slug:slug>/dataset/feature-config/", FeatureEngineeringConfigUpdateView.as_view(), name="feature_config"),
    path("<slug:slug>/dataset/split-config/", SplitConfigUpdateView.as_view(), name="split_config"),
]
