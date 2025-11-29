import uuid
from django.db.models import Q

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
    - cookie_id
    - IP
    - user_agent
    değerlerinden en az biri eşleşiyorsa engelliyoruz.
    """
    cookie_name = f"poll_{poll.public_slug}"
    cookie_id = request.COOKIES.get(cookie_name, "")

    ip = get_client_ip(request)
    ua = get_user_agent(request)

    q = Q()
    if cookie_id:
        q |= Q(cookie_id=cookie_id)
    if ip:
        q |= Q(client_ip=ip)
    if ua:
        q |= Q(user_agent=ua)

    if not q:
        return False

    return PollResponse.objects.filter(poll=poll).filter(q).exists()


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
