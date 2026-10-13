class Cart:
    def __init__(self, request):
        self.session = request.session
        cart = self.session.get('cart')
        if not cart:
            cart = self.session['cart'] = {}
        self.cart = cart

    def add(self, product, variant, quantity=1):
        key = f"{product.id}_{variant.id}"
        if key not in self.cart:
            self.cart[key] = {
                'quantity': 0,
                'price': float(product.final_price),
                'variant_id': variant.id,
                'product_id': product.id,
                'product_name': product.name,
                'variant_color': variant.color,
                'variant_size': variant.size,
            }
        self.cart[key]['quantity'] += quantity
        self.save()

    def save(self):
        self.session.modified = True

    def remove(self, key):
        if key in self.cart:
            del self.cart[key]
            self.save()

    def __iter__(self):
        """Перебор товаров в корзине (для {% for item in cart %})"""
        from shop.models import ProductVariant

        for key, item in self.cart.items():
            try:
                variant = ProductVariant.objects.get(id=item['variant_id'])
                item['variant'] = variant
                item['total_price'] = float(item['price']) * int(item['quantity'])
                yield item
            except ProductVariant.DoesNotExist:
                continue

    def get_cart_items(self):
        from shop.models import ProductVariant

        items = []
        for key, item in self.cart.items():
            try:
                variant = ProductVariant.objects.get(id=item['variant_id'])
                product = variant.product

                # Берём фото варианта, если нет — главное фото товара
                image_url = None
                if variant.image:
                    image_url = variant.image.url
                else:
                    img = product.images.filter(is_main=True).first()
                    if img:
                        image_url = img.image.url
                    elif product.images.exists():
                        image_url = product.images.first().image.url

                items.append({
                    'key': key,
                    'product_name': item.get('product_name', product.name),
                    'variant_color': item.get('variant_color', ''),
                    'variant_size': item.get('variant_size', ''),
                    'quantity': item['quantity'],
                    'price': float(item['price']),
                    'total_price': float(item['price']) * int(item['quantity']),
                    'image': image_url,
                    'variant_id': variant.id,
                    'product_id': product.id,
                    'old_price': float(product.price) if product.discount_price else None,
                })
            except ProductVariant.DoesNotExist:
                continue
        return items

    def get_total_price(self):
        total = 0
        for item in self.cart.values():
            total += float(item['price']) * int(item['quantity'])
        return total

    def clear(self):
        self.session['cart'] = {}
        self.save()