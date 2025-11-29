from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect
from django.conf import settings
from django.conf.urls.static import static


def root_redirect_view(request):
    """
    Kullanıcı giriş yapmışsa doğrudan panel sayfasına,
    değilse login sayfasına yönlendirilir.
    """
    if request.user.is_authenticated:
        return redirect("projects:panel")
    return redirect("accounts:login")


urlpatterns = [
    path("", root_redirect_view, name="root"),
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("polls.urls")), 
    path("", include("projects.urls")),
    path("", include("datasets.urls")),
    path("", include("ml_experiments.urls")),
    path("", include("dashboard.urls")),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)