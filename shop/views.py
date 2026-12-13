from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q, Count
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.core.paginator import Paginator
from django.db import transaction
import json
from .models import Category, Product, ProductVariant, ProductType, Tag
from .cart import Cart
from wishlist.models import Wishlist
from orders.models import Order, OrderItem
from orders.utils import (
    calculate_delivery_from_coords,
    calculate_delivery_from_address,
    suggest_addresses,
)


ITEMS_PER_PAGE = 9


def _apply_filters(products, request):
    query = request.GET.get('q', '').strip()
    if query:
        products = products.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(tags__name__icontains=query) |
            Q(brand__icontains=query)
        ).distinct()

    categories = request.GET.get('category', '')
    if categories:
        cat_list = [c.strip() for c in categories.split(',') if c.strip()]
        if cat_list:
            products = products.filter(category__name__in=cat_list)

    materials = request.GET.get('material', '')
    if materials:
        mat_list = [m.strip() for m in materials.split(',') if m.strip()]
        if mat_list:
            products = products.filter(product_types__type='material', product_types__name__in=mat_list).distinct()

    shapes = request.GET.get('shape', '')
    if shapes:
        shape_list = [s.strip() for s in shapes.split(',') if s.strip()]
        if shape_list:
            products = products.filter(product_types__type='shape', product_types__name__in=shape_list).distinct()

    brands = request.GET.get('brand', '')
    if brands:
        brand_list = [b.strip() for b in brands.split(',') if b.strip()]
        if brand_list:
            products = products.filter(brand__in=brand_list)

    tags = request.GET.get('tag', '')
    if tags:
        tag_list = [t.strip() for t in tags.split(',') if t.strip()]
        if tag_list:
            products = products.filter(tags__name__in=tag_list).distinct()

    return products, query


def _apply_sort(products, request):
    sort = request.GET.get('sort', 'default')
    if sort == 'price-asc':
        return products.order_by('price')
    elif sort == 'price-desc':
        return products.order_by('-price')
    elif sort == 'name-asc':
        return products.order_by('name')
    return products.order_by('-created')


def home(request):
    featured = (
        Product.objects
        .filter(available=True)
        .select_related('category')
        .prefetch_related('images', 'variants')
        [:8]
    )
    categories = Category.objects.all()
    return render(request, 'shop/pages/home.html', {
        'featured': featured,
        'categories': categories
    })


def catalog(request):
    base_products = Product.objects.filter(available=True)
    products, query = _apply_filters(base_products, request)
    products = _apply_sort(products, request)

    paginator = Paginator(products, ITEMS_PER_PAGE)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    def count_with_exclusions(exclude_type=None):
        qs = Product.objects.filter(available=True)

        cats = request.GET.get('category', '')
        if cats and exclude_type != 'category':
            qs = qs.filter(category__name__in=[c.strip() for c in cats.split(',') if c.strip()])

        mats = request.GET.get('material', '')
        if mats and exclude_type != 'material':
            qs = qs.filter(product_types__type='material', product_types__name__in=[m.strip() for m in mats.split(',') if m.strip()]).distinct()

        shapes = request.GET.get('shape', '')
        if shapes and exclude_type != 'shape':
            qs = qs.filter(product_types__type='shape', product_types__name__in=[s.strip() for s in shapes.split(',') if s.strip()]).distinct()

        brands = request.GET.get('brand', '')
        if brands and exclude_type != 'brand':
            qs = qs.filter(brand__in=[b.strip() for b in brands.split(',') if b.strip()])

        if query and exclude_type != 'query':
            qs = qs.filter(
                Q(name__icontains=query) |
                Q(description__icontains=query) |
                Q(tags__name__icontains=query) |
                Q(brand__icontains=query)
            ).distinct()

        return qs

    categories_qs = count_with_exclusions('category')
    categories = Category.objects.annotate(
        product_count=Count('products', filter=Q(products__in=categories_qs))
    ).order_by('-product_count', 'name')

    materials_qs = count_with_exclusions('material')
    materials = ProductType.objects.filter(type='material').annotate(
        product_count=Count('products', filter=Q(products__in=materials_qs))
    ).order_by('-product_count', 'name')

    shapes_qs = count_with_exclusions('shape')
    shapes = ProductType.objects.filter(type='shape').annotate(
        product_count=Count('products', filter=Q(products__in=shapes_qs))
    ).order_by('-product_count', 'name')

    brands_qs = count_with_exclusions('brand')
    brands = Product.objects.filter(
        id__in=brands_qs.values_list('id', flat=True)
    ).exclude(brand='').values_list('brand', flat=True).distinct().order_by('brand')

    tags = Tag.objects.all()

    wishlist_ids = []
    if request.user.is_authenticated:
        wishlist_ids = list(Wishlist.objects.filter(user=request.user).values_list('product_id', flat=True))

    active_filters = {
        'category': [c.strip() for c in request.GET.get('category', '').split(',') if c.strip()],
        'material': [m.strip() for m in request.GET.get('material', '').split(',') if m.strip()],
        'shape': [s.strip() for s in request.GET.get('shape', '').split(',') if s.strip()],
        'brand': [b.strip() for b in request.GET.get('brand', '').split(',') if b.strip()],
        'tag': [t.strip() for t in request.GET.get('tag', '').split(',') if t.strip()],
    }

    active_parts = []
    if active_filters['category']: active_parts.extend(active_filters['category'])
    if active_filters['material']: active_parts.extend(active_filters['material'])
    if active_filters['shape']: active_parts.extend(active_filters['shape'])
    if active_filters['brand']: active_parts.extend(active_filters['brand'])
    if active_filters['tag']: active_parts.extend(active_filters['tag'])

    if query:
        page_title = f'Поиск: "{query}"'
    elif active_parts:
        unique = list(dict.fromkeys(active_parts))
        page_title = ' • '.join(unique[:4]) + (f' +{len(unique)-4}' if len(unique) > 4 else '')
    else:
        page_title = 'Оправы'

    context = {
        'products': page_obj,
        'page_obj': page_obj,
        'paginator': paginator,
        'categories': categories,
        'materials': materials,
        'shapes': shapes,
        'brands': brands,
        'tags': tags,
        'query': query,
        'wishlist_ids': wishlist_ids,
        'active_filters': active_filters,
        'current_sort': request.GET.get('sort', 'default'),
        'total_count': paginator.count,
        'page_title': page_title,
    }

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        from django.template.loader import render_to_string
        return JsonResponse({
            'success': True,
            'products_html': render_to_string('shop/partials/_product_grid.html', context, request=request),
            'pagination_html': render_to_string('shop/partials/_pagination.html', context, request=request),
            'total_count': paginator.count,
            'page_title': page_title,
            'active_filters': active_filters,
        })

    return render(request, 'shop/pages/catalog.html', context)


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    products = category.products.filter(available=True).select_related('category').prefetch_related('images', 'variants')
    return render(request, 'shop/pages/category_detail.html', {
        'category': category,
        'products': products
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects
        .select_related('category')
        .prefetch_related('images', 'tags', 'product_types', 'variants'),
        slug=slug
    )
    variants = product.variants.all()
    in_wishlist = False
    in_cart = False

    if request.user.is_authenticated:
        in_wishlist = Wishlist.objects.filter(user=request.user, product=product).exists()

    cart = Cart(request)
    variant_ids = [v.id for v in variants]
    for key, item in cart.cart.items():
        try:
            variant_id = int(key.split('_')[1])
            if variant_id in variant_ids:
                in_cart = True
                break
        except (IndexError, ValueError):
            continue

    return render(request, 'shop/pages/product_detail.html', {
        'product': product,
        'variants': variants,
        'in_wishlist': in_wishlist,
        'in_cart': in_cart,
    })


def cart_detail(request):
    cart = Cart(request)
    cart_items = cart.get_cart_items()
    return render(request, 'shop/pages/cart.html', {
        'cart': cart,
        'cart_items': cart_items
    })


def cart_add(request, variant_id):
    variant = get_object_or_404(ProductVariant, id=variant_id)
    cart = Cart(request)
    cart.add(variant.product, variant)
    return redirect('cart_detail')


def cart_remove(request, key):
    cart = Cart(request)
    cart.remove(key)
    return redirect('cart_detail')


@require_http_methods(["POST"])
def suggest_address_ajax(request):
    """AJAX: возвращает подсказки адресов из DaData."""
    try:
        data = json.loads(request.body)
        query = data.get('query', '').strip()
        if len(query) < 3:
            return JsonResponse({'success': True, 'suggestions': []})
        suggestions = suggest_addresses(query)
        return JsonResponse({'success': True, 'suggestions': suggestions})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@require_http_methods(["POST"])
def postal_offices_ajax(request):
    """AJAX: подсказки или ближайшие отделения Почты России."""
    try:
        data = json.loads(request.body)
        query = data.get('query', '').strip()
        lat = data.get('lat')
        lon = data.get('lon')

        from orders.utils import suggest_postal_offices, geolocate_postal_offices

        if lat is not None and lon is not None:
            offices = geolocate_postal_offices(lat, lon, radius=10000)
        elif query and len(query) >= 3:
            offices = suggest_postal_offices(query)
        else:
            return JsonResponse({'success': True, 'offices': []})

        return JsonResponse({'success': True, 'offices': offices})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@require_http_methods(["POST"])
def calculate_delivery_ajax(request):
    """AJAX: стоимость доставки (курьер / почта / самовывоз)."""
    try:
        data = json.loads(request.body)
        method = data.get('method', 'courier')
        cart = Cart(request)
        cart_total = cart.get_total_price()

        if method == 'pickup':
            return JsonResponse({
                'success': True,
                'delivery_price': '0.00',
                'distance': 0,
                'is_pickup': True,
            })

        if method == 'post':
            from orders.utils import calculate_post_price
            result = calculate_post_price()
            return JsonResponse({
                'success': True,
                'delivery_price': f"{result['delivery_price']:.2f}",
                'distance': 0,
                'is_post': True,
            })

        lat = data.get('lat')
        lon = data.get('lon')
        address = data.get('address', '').strip()

        if lat is not None and lon is not None:
            result = calculate_delivery_from_coords(lat, lon)
        elif address:
            result = calculate_delivery_from_address(address)
        else:
            return JsonResponse({'success': False, 'error': 'Не указан адрес'}, status=400)

        if result.get('error'):
            return JsonResponse({'success': False, 'error': result['error']})

        return JsonResponse({
            'success': True,
            'distance': result['distance'],
            'delivery_price': f"{result['delivery_price']:.2f}",
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@transaction.atomic
def checkout(request):
    cart = Cart(request)
    if not cart.cart:
        return redirect('cart_detail')

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip()
        address = request.POST.get('address', '').strip()
        comment = request.POST.get('comment', '').strip()
        lat = request.POST.get('lat', '').strip()
        lon = request.POST.get('lon', '').strip()
        delivery_method = request.POST.get('delivery_method', 'courier')
        payment_method = request.POST.get('payment_method', 'cash_courier')
        postal_code = request.POST.get('postal_code', '').strip()

        # === Детали курьера ===
        apartment = request.POST.get('apartment', '').strip()
        entrance = request.POST.get('entrance', '').strip()
        floor = request.POST.get('floor', '').strip()
        intercom = request.POST.get('intercom', '').strip()
        delivery_date = request.POST.get('delivery_date', '').strip() or None
        delivery_time = request.POST.get('delivery_time', '').strip()
        leave_at_door = request.POST.get('leave_at_door') == 'on'

        if not email or '@' not in email:
            return render(request, 'shop/pages/checkout.html', {
                'cart': cart,
                'error': 'Email обязателен для оформления заказа',
                'form_data': request.POST,
            })

        if delivery_method == 'courier' and not address:
            return render(request, 'shop/pages/checkout.html', {
                'cart': cart,
                'error': 'Укажите адрес для курьерской доставки',
                'form_data': request.POST,
            })

        if delivery_method == 'post' and not address:
            return render(request, 'shop/pages/checkout.html', {
                'cart': cart,
                'error': 'Выберите отделение Почты',
                'form_data': request.POST,
            })

        valid_deliveries = ['pickup', 'courier', 'post']
        if delivery_method not in valid_deliveries:
            delivery_method = 'courier'

        valid_payments = {
            'pickup': ['cash_pickup'],
            'courier': ['cash_courier'],
            'post': ['cod'],
        }
        if payment_method not in valid_payments.get(delivery_method, []):
            payment_method = valid_payments[delivery_method][0]

        cart_total = cart.get_total_price()

        if delivery_method == 'pickup':
            delivery_price = 0
            delivery_distance = 0
            final_address = 'Санкт-Петербург, площадь Стачек, 5 (самовывоз)'
            lat_val, lon_val = None, None
        elif delivery_method == 'post':
            from orders.utils import calculate_post_price
            post = calculate_post_price()
            delivery_price = post['delivery_price']
            delivery_distance = 0
            final_address = address
            lat_val, lon_val = None, None
        else:
            if lat and lon:
                delivery = calculate_delivery_from_coords(lat, lon)
            else:
                delivery = calculate_delivery_from_address(address)

            if delivery.get('error'):
                return render(request, 'shop/pages/checkout.html', {
                    'cart': cart,
                    'error': f"Ошибка расчёта доставки: {delivery['error']}",
                    'form_data': request.POST,
                })

            delivery_price = delivery['delivery_price']
            delivery_distance = delivery['distance']
            final_address = address
            lat_val = delivery.get('lat')
            lon_val = delivery.get('lon')

        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            total_amount=cart_total,
            delivery_method=delivery_method,
            delivery_price=delivery_price,
            delivery_distance=delivery_distance,
            delivery_lat=lat_val,
            delivery_lon=lon_val,
            delivery_postal_code=postal_code,
            apartment=apartment,
            entrance=entrance,
            floor=floor,
            intercom=intercom,
            delivery_date=delivery_date,
            delivery_time=delivery_time,
            leave_at_door=leave_at_door,
            payment_method=payment_method,
            full_name=full_name,
            email=email,
            phone=phone,
            address=final_address,
            comment=comment
        )

        for item in cart.get_cart_items():
            variant = get_object_or_404(ProductVariant, id=item['variant_id'])
            OrderItem.objects.create(
                order=order,
                variant=variant,
                quantity=item['quantity'],
                price=item['price']
            )

        cart.clear()
        return render(request, 'shop/pages/success.html', {'order': order})

    return render(request, 'shop/pages/checkout.html', {'cart': cart})


@require_http_methods(["POST"])
def cart_add_ajax(request):
    try:
        data = json.loads(request.body)
        cart = Cart(request)

        if data.get('get_count'):
            total_items = sum(item['quantity'] for item in cart.cart.values())
            return JsonResponse({'success': True, 'total_items': total_items})

        variant_id = data.get('variant_id')
        quantity = int(data.get('quantity', 1))

        if not variant_id:
            return JsonResponse({'success': False, 'message': 'variant_id обязателен'}, status=400)

        variant = get_object_or_404(ProductVariant, id=variant_id)

        key = f"{variant.product.id}_{variant.id}"
        current_qty = cart.cart.get(key, {}).get('quantity', 0)
        if current_qty + quantity > variant.stock:
            return JsonResponse({
                'success': False,
                'message': f'На складе только {variant.stock} шт.'
            }, status=400)

        cart.add(variant.product, variant, quantity)
        total_items = sum(item['quantity'] for item in cart.cart.values())

        return JsonResponse({
            'success': True,
            'message': f'{variant.product.name} добавлен в корзину',
            'total_items': total_items
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=400)


def buy_now(request, variant_id):
    """Добавляет товар в корзину и редиректит на /checkout/."""
    variant = get_object_or_404(ProductVariant, id=variant_id)
    cart = Cart(request)

    key = f"{variant.product.id}_{variant.id}"
    current_qty = cart.cart.get(key, {}).get('quantity', 0)
    if current_qty + 1 > variant.stock:
        return redirect('checkout')

    cart.add(variant.product, variant, quantity=1)
    return redirect('checkout')


def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'shop/auth/register.html', {'form': form})


@login_required
def profile(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at').prefetch_related('items__variant__product')
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product').prefetch_related('product__images')

    status_filter = request.GET.get('status', '')

    if status_filter == 'active':
        orders = orders.filter(status__in=['pending', 'paid', 'assembling', 'shipped', 'delivering'])
    elif status_filter == 'delivered':
        orders = orders.filter(status='delivered')
    elif status_filter == 'cancelled':
        orders = orders.filter(status='cancelled')

    all_orders = Order.objects.filter(user=request.user)
    counts = {
        'all': all_orders.count(),
        'active': all_orders.filter(status__in=['pending', 'paid', 'assembling', 'shipped', 'delivering']).count(),
        'delivered': all_orders.filter(status='delivered').count(),
        'cancelled': all_orders.filter(status='cancelled').count(),
    }

    context = {
        'user': request.user,
        'orders': orders,
        'wishlist_items': wishlist_items,
        'status_filter': status_filter,
        'counts': counts,
    }
    return render(request, 'shop/pages/profile.html', context)


@login_required
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__variant__product__images'),
        id=order_id,
        user=request.user
    )
    return render(request, 'shop/pages/order_detail.html', {'order': order})


@login_required
@require_http_methods(["POST"])
def order_cancel(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if order.can_cancel:
        order.status = 'cancelled'
        order.save()
        return JsonResponse({'success': True, 'message': 'Заказ отменён'})
    return JsonResponse({'success': False, 'message': 'Заказ нельзя отменить'}, status=400)


@require_http_methods(["POST"])
def cart_update_ajax(request):
    try:
        data = json.loads(request.body)
        key = data.get('key')
        quantity = int(data.get('quantity', 1))

        cart = Cart(request)

        if key not in cart.cart:
            return JsonResponse({'success': False, 'message': 'Товар не найден'}, status=400)

        if quantity > 0:
            variant_id = cart.cart[key].get('variant_id')
            if variant_id:
                variant = ProductVariant.objects.filter(id=variant_id).first()
                if variant and quantity > variant.stock:
                    return JsonResponse({
                        'success': False,
                        'message': f'На складе только {variant.stock} шт.'
                    }, status=400)

        if quantity <= 0:
            cart.remove(key)
        else:
            cart.cart[key]['quantity'] = quantity
            cart.save()

        total_price = cart.get_total_price()
        total_items = sum(item['quantity'] for item in cart.cart.values())

        item_total_price = None
        if key in cart.cart:
            item_total_price = float(cart.cart[key]['price']) * cart.cart[key]['quantity']

        return JsonResponse({
            'success': True,
            'total_price': f"{total_price:.2f}",
            'total_items': total_items,
            'item_total_price': f"{item_total_price:.2f}" if item_total_price else None
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=400)


@require_http_methods(["POST"])
def cart_remove_ajax(request):
    try:
        data = json.loads(request.body)
        key = data.get('key')
        variant_id = data.get('variant_id')

        cart = Cart(request)

        if variant_id:
            for cart_key, item in list(cart.cart.items()):
                if item.get('variant_id') == int(variant_id):
                    cart.remove(cart_key)
                    break
        elif key:
            cart.remove(key)

        total_price = cart.get_total_price()
        total_items = sum(item['quantity'] for item in cart.cart.values())

        return JsonResponse({
            'success': True,
            'total_price': f"{total_price:.2f}",
            'total_items': total_items
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=400)