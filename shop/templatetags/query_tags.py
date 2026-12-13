from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def querystring(context, **kwargs):
    """Обновляет GET-параметры в текущем URL.

    Использование в шаблоне:
        {% querystring page=2 %}         → ?page=2&сохранит остальные параметры
        {% querystring page=2 sort='' %} → удалит sort, добавит page=2
    """
    request = context['request']
    updated = request.GET.copy()
    for key, value in kwargs.items():
        if value is None or value == '':
            updated.pop(key, None)
        else:
            updated[key] = value
    return updated.urlencode()