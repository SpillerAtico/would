from .models import Category, Product


def navbar_categories(request):
    return {
        'navbar_categories': Category.objects.exclude(name='Детские')
    }


def navbar_brands(request):

    brands = Product.objects.exclude(brand='').values_list('brand', flat=True).distinct().order_by('brand')
    return {
        'navbar_brands': list(brands)
    }