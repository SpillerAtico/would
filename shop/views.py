from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q, Count
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
import json
from .models import Category, Product, ProductVariant, ProductType, Tag
from .cart import Cart
from wishlist.models import Wishlist
from orders.models import Order, OrderItem


def home(request):
    featured = Product.objects.filter(available=True)[:8]
    categories = Category.objects.all()
    return render(request, 'shop/pages/home.html', {
        'featured': featured,
        'categories': categories
    })


def catalog(request):
    products = Product.objects.filter(available=True)

    category_filter = request.GET.get('category')
    material_filter = request.GET.get('material')
    shape_filter = request.GET.get('shape')
    brand_filter = request.GET.get('brand')
    tag_filter = request.GET.get('tag')
    query = request.GET.get('q')

    if category_filter:
        products = products.filter(category__name=category_filter)
    if material_filter:
        products = products.filter(product_types__name=material_filter, product_types__type='material')
    if shape_filter:
        products = products.filter(product_types__name=shape_filter, product_types__type='shape')
    if brand_filter:
        products = products.filter(brand=brand_filter)
    if tag_filter:
        products = products.filter(tags__name=tag_filter)

    if query:
        products = products.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(tags__name__icontains=query) |
            Q(brand__icontains=query)
        ).distinct()

    products = products.distinct()

    categories = Category.objects.annotate(product_count=Count('products'))
    materials = ProductType.objects.filter(type='material').annotate(product_count=Count('products'))
    shapes = ProductType.objects.filter(type='shape').annotate(product_count=Count('products'))
    brands = Product.objects.exclude(brand='').values_list('brand', flat=True).distinct()
    tags = Tag.objects.all()

    wishlist_ids = []
    if request.user.is_authenticated:
        wishlist_ids = list(Wishlist.objects.filter(user=request.user).values_list('product_id', flat=True))

    return render(request, 'shop/pages/catalog.html', {
        'products': products,
        'categories': categories,
        'materials': materials,
        'shapes': shapes,
        'brands': brands,
        'tags': tags,
        'query': query,
        'wishlist_ids': wishlist_ids,
    })


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    products = category.products.filter(available=True)
    return render(request, 'shop/pages/category_detail.html', {
        'category': category,
        'products': products
    })


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug)
    variants = product.variants.all()
    in_wishlist = False
    if request.user.is_authenticated:
        in_wishlist = Wishlist.objects.filter(user=request.user, product=product).exists()

    return render(request, 'shop/pages/product_detail.html', {
        'product': product,
        'variants': variants,
        'in_wishlist': in_wishlist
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


def checkout(request):
    cart = Cart(request)
    if not cart.cart:
        return redirect('cart_detail')

    if request.method == 'POST':
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            total_amount=cart.get_total_price(),
            address=request.POST.get('address', ''),
            phone=request.POST.get('phone', ''),
            comment=request.POST.get('comment', '')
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
        variant_id = data.get('variant_id')
        quantity = int(data.get('quantity', 1))

        variant = get_object_or_404(ProductVariant, id=variant_id)
        cart = Cart(request)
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
    variant = get_object_or_404(ProductVariant, id=variant_id)

    if request.method == 'POST':
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            total_amount=float(variant.product.final_price) * int(request.POST.get('quantity', 1)),
            address=request.POST.get('address', ''),
            phone=request.POST.get('phone', ''),
            comment=request.POST.get('comment', '')
        )

        OrderItem.objects.create(
            order=order,
            variant=variant,
            quantity=int(request.POST.get('quantity', 1)),
            price=float(variant.product.final_price)
        )

        return render(request, 'shop/pages/success.html', {'order': order})

    return render(request, 'shop/checkout/buy_now.html', {
        'variant': variant,
        'product': variant.product
    })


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
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product')

    context = {
        'user': request.user,
        'orders': orders,
        'wishlist_items': wishlist_items,
    }
    return render(request, 'shop/pages/profile.html', context)


@require_http_methods(["POST"])
def cart_update_ajax(request):
    try:
        data = json.loads(request.body)
        key = data.get('key')
        quantity = int(data.get('quantity', 1))

        cart = Cart(request)

        if key not in cart.cart:
            return JsonResponse({'success': False, 'message': 'Товар не найден'}, status=400)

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

        cart = Cart(request)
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