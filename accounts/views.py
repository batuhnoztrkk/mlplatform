from django.contrib.auth.views import LoginView
from django.urls import reverse_lazy


class UserLoginView(LoginView):
    """
    Kullanıcı girişi için özelleştirilmiş login view.
    Sadece kullanıcı adı ve şifre ile giriş yapılır, kayıt ekranı yoktur.
    """

    template_name = "accounts/login.html"
    redirect_authenticated_user = True  # Zaten giriş yapmışsa /panel/ sayfasına gönder

    def get_success_url(self):
        """
        Başarılı giriş sonrasında yönlendirilecek URL.
        Varsayılan olarak ayarlanan LOGIN_REDIRECT_URL kullanılır.
        """
        return reverse_lazy("projects:panel")
