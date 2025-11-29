from django.urls import path
from . import views

app_name = "polls"

urlpatterns = [
    # sadece proje sahibi / login olan
    path("<slug:slug>/pool/generate/", views.PollGenerateView.as_view(), name="generate"),

    # herkese açık form ve sonuç sayfaları
    path("<slug:slug>/pool/", views.PollPublicView.as_view(), name="public"),
    path("<slug:slug>/pool/result/", views.PollResultView.as_view(), name="result"),
]
