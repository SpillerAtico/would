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
                'variant_size': variant.size
            }
        self.cart[key]['quantity'] += quantity
        self.save()

    def save(self):
        self.session.modified = True

    def remove(self, key):
        if key in self.cart:
            del self.cart[key]
            self.save()

    def get_cart_items(self):
        from shop.models import ProductVariant
        items = []
        for key, item in self.cart.items():
            variant = ProductVariant.objects.get(id=item['variant_id'])
            items.append({
                'key': key,
                'product_name': item['product_name'],
                'variant_color': item['variant_color'],
                'variant_size': item['variant_size'],
                'quantity': item['quantity'],
                'price': item['price'],
                'total_price': item['price'] * item['quantity'],
                'image': variant.image.url if variant.image else None,
                'variant_id': variant.id,
                'old_price': None,
            })
        return items

    def get_total_price(self):
        total = 0
        for item in self.cart.values():
            total += float(item['price']) * int(item['quantity'])
        return total

    def clear(self):
        self.session['cart'] = {}
        self.save()