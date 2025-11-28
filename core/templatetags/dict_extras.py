from django import template

register = template.Library()


@register.filter
def dict_get(value, key):
    """
    Template içinde sözlük (dict) içinden dinamik key ile değer okumak için
    yardımcı filtre.

    Örnek kullanım:
        {{ my_dict|dict_get:"kolon_adi" }}
    veya
        {{ row|dict_get:col }}  # col değişkeni dinamik kolon adı
    """
    if not isinstance(value, dict):
        return ""
    return value.get(key, "")
