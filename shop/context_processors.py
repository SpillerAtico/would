from django.core.cache import cache
from .models import Category, Product


def navbar_categories(request):
    """Кэшируем список категорий на 5 минут."""
    categories = cache.get('navbar_categories')
    if categories is None:
        categories = list(
            Category.objects
            .exclude(name='Детские')
            .only('id', 'name', 'slug')
        )
        cache.set('navbar_categories', categories, 300)
    return {'navbar_categories': categories}


def navbar_brands(request):
    """Кэшируем список брендов на 5 минут."""
    brands = cache.get('navbar_brands')
    if brands is None:
        brands = list(
            Product.objects
            .exclude(brand='')
            .values_list('brand', flat=True)
            .distinct()
            .order_by('brand')
        )
        cache.set('navbar_brands', brands, 300)
    return {'navbar_brands': brands}