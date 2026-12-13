from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
import json
from shop.models import Product
from .models import Wishlist


@login_required
def wishlist_view(request):
    items = Wishlist.objects.filter(user=request.user).select_related('product')
    return render(request, 'shop/pages/wishlist.html', {'items': items})


@login_required
def add_to_wishlist(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    Wishlist.objects.get_or_create(user=request.user, product=product)

    next_url = request.META.get('HTTP_REFERER')
    if next_url:
        return redirect(next_url)
    return redirect('product_detail', slug=product.slug)


@login_required
def remove_from_wishlist(request, product_id):
    Wishlist.objects.filter(user=request.user, product_id=product_id).delete()

    next_url = request.META.get('HTTP_REFERER')
    if next_url:
        return redirect(next_url)
    return redirect('wishlist_view')


@require_http_methods(["POST"])
def toggle_wishlist_ajax(request):
    # Аноним — возвращаем JSON с редиректом, чтобы фронт корректно обработал
    if not request.user.is_authenticated:
        return JsonResponse({'success': False, 'redirect': '/accounts/login/'})

    try:
        data = json.loads(request.body)
        product_id = data.get('product_id')
        product = get_object_or_404(Product, id=product_id)

        item, created = Wishlist.objects.get_or_create(user=request.user, product=product)

        if not created:
            item.delete()
            in_wishlist = False
        else:
            in_wishlist = True

        return JsonResponse({
            'success': True,
            'in_wishlist': in_wishlist
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=400)