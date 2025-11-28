from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView


class PanelView(LoginRequiredMixin, TemplateView):
    """
    Kullanıcının giriş yaptıktan sonra yönlendirileceği ana panel sayfası.
    Bu sayfada kullanıcının projeleri listelenecek ve 'Yeni Proje Oluştur'
    butonu bulunacaktır.
    """

    template_name = "projects/panel.html"
