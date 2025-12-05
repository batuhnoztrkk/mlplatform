import uuid
from django.db.models import Q
import qrcode
from django.core.files.base import ContentFile
from io import BytesIO
from .models import PollConfig, PollResponse


def get_client_ip(request):
    """
    Proxy arkasında olma ihtimaline karşı X_FORWARDED_FOR'u da kontrol ediyoruz.
    """
    x_fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_fwd:
        return x_fwd.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or ""


def get_user_agent(request):
    ua = request.META.get("HTTP_USER_AGENT", "") or ""
    return ua[:400]


def has_already_answered(request, poll: PollConfig) -> bool:
    """
    Aynı kullanıcıyı tekrar ankete sokmamak için:
    - Sadece IP'ye bakmak yerine
    - IP + cookie_id ikilisine bakıyoruz.

    Aynı IP'den fakat farklı tarayıcılardan (farklı cookie_id) katılım serbest.
    user_agent bu kontrolde kullanılmıyor, sadece kayıtta tutuluyor.
    """
    cookie_name = f"poll_{poll.public_slug}"
    cookie_id = request.COOKIES.get(cookie_name, "")

    # IP'yi yine alıyoruz ama kontrolü cookie merkezli yapacağız
    ip = get_client_ip(request)

    # Cookie yoksa bu kullanıcı bizim için "yeni" sayılır
    if not cookie_id:
        return False

    qs = PollResponse.objects.filter(
        poll=poll,
        cookie_id=cookie_id,
    )

    # IP de varsa, eşleşmeyi biraz daha sıkı yapalım:
    # Aynı cookie_id + aynı IP kombinasyonu varsa engelle.
    if ip:
        qs = qs.filter(client_ip=ip)

    return qs.exists()


def build_response_cookie(response, poll: PollConfig, existing_cookie: str | None = None):
    cookie_name = f"poll_{poll.public_slug}"
    if existing_cookie:
        cookie_id = existing_cookie
    else:
        cookie_id = uuid.uuid4().hex

    # 1 yıl dursun
    max_age = 60 * 60 * 24 * 365
    response.set_cookie(cookie_name, cookie_id, max_age=max_age, httponly=False)
    return cookie_id

def generate_qr_code(url: str):
    """
    Verilen URL için PNG formatında bir QR code üretir 
    ve ContentFile döndürür.
    """
    qr = qrcode.QRCode(
        version=1,
        box_size=10,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    buf = BytesIO()
    img.save(buf, format="PNG")
    return ContentFile(buf.getvalue(), name="qr.png")