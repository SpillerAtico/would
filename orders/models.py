from django.db import models
from django.contrib.auth.models import User
from shop.models import ProductVariant


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'В обработке'),
        ('paid', 'Оплачен'),
        ('assembling', 'Собирается'),
        ('shipped', 'Передан курьеру'),
        ('delivering', 'В пути'),
        ('delivered', 'Доставлен'),
        ('cancelled', 'Отменён'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Пользователь", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default="pending", choices=STATUS_CHOICES)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    full_name = models.CharField("Имя получателя", max_length=200, blank=True)
    email = models.EmailField("Email", blank=True)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    comment = models.TextField(blank=True)

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        ordering = ['-created_at']

    def __str__(self):
        return f"Заказ #{self.id} - {self.user.username if self.user else 'Аноним'}"

    def get_status_step(self):
        steps = {
            'pending': 1,
            'paid': 2,
            'assembling': 3,
            'shipped': 4,
            'delivering': 5,
            'delivered': 6,
            'cancelled': 0,
        }
        return steps.get(self.status, 0)

    def can_cancel(self):
        return self.status in ['pending', 'paid', 'assembling']


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.variant.product.name} x {self.quantity}"

    @property
    def total_price(self):
        return float(self.price) * self.quantity