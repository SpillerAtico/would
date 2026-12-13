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

    DELIVERY_CHOICES = [
        ('pickup', 'Самовывоз'),
        ('courier', 'Курьером по Санкт-Петербургу'),
        ('post', 'Почтой России'),
    ]

    PAYMENT_CHOICES = [
        ('cash_courier', 'Наличными курьеру'),
        ('cash_pickup', 'Наличными при самовывозе'),
        ('cod', 'Наложенный платёж'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Пользователь", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default="pending", choices=STATUS_CHOICES)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Сумма товаров")

    # === Доставка ===
    delivery_method = models.CharField(
        max_length=20,
        choices=DELIVERY_CHOICES,
        default='courier',
        verbose_name="Способ доставки"
    )
    delivery_price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Стоимость доставки")
    delivery_distance = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Расстояние (км)")
    delivery_lat = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name="Широта")
    delivery_lon = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name="Долгота")
    delivery_postal_code = models.CharField(max_length=20, blank=True, verbose_name="Почтовый индекс")

    # === Курьер: детали адреса ===
    apartment = models.CharField(max_length=20, blank=True, verbose_name="Квартира/офис")
    entrance = models.CharField(max_length=20, blank=True, verbose_name="Подъезд")
    floor = models.CharField(max_length=20, blank=True, verbose_name="Этаж")
    intercom = models.CharField(max_length=20, blank=True, verbose_name="Код домофона")

    # === Курьер: время доставки ===
    delivery_date = models.DateField(null=True, blank=True, verbose_name="Дата доставки")
    delivery_time = models.CharField(max_length=20, blank=True, verbose_name="Время доставки")
    leave_at_door = models.BooleanField(default=False, verbose_name="Оставить у двери")

    # === Оплата ===
    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_CHOICES,
        default='cash_courier',
        verbose_name="Способ оплаты"
    )

    # === Контакты ===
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

    @property
    def grand_total(self):
        return float(self.total_amount) + float(self.delivery_price)

    def get_status_step(self):
        steps = {
            'pending': 1,
            'assembling': 2,
            'shipped': 3,
            'delivering': 4,
            'delivered': 5,
            'cancelled': 0,
        }
        return steps.get(self.status, 0)

    @property
    def can_cancel(self):
        return self.status in ['pending', 'paid', 'assembling']

    @property
    def payment_label(self):
        if self.payment_method == 'cash_courier':
            return 'Наличными курьеру'
        elif self.payment_method == 'cash_pickup':
            return 'Наличными при самовывозе'
        elif self.payment_method == 'cod':
            return 'Наложенный платёж'
        return self.get_payment_method_display()

    @property
    def delivery_label(self):
        if self.delivery_method == 'pickup':
            return 'Самовывоз'
        elif self.delivery_method == 'courier':
            return 'Курьером'
        elif self.delivery_method == 'post':
            return 'Почтой России'
        return self.get_delivery_method_display()

    @property
    def status_steps(self):
        if self.delivery_method == 'pickup':
            steps = [
                {'key': 'pending',    'label': 'Оформлен',        'icon': 'check'},
                {'key': 'assembling', 'label': 'Собирается',      'icon': 'box'},
                {'key': 'shipped',    'label': 'Готов к выдаче',  'icon': 'clipboard-check'},
                {'key': 'delivered',  'label': 'Выдан',           'icon': 'hand-holding'},
            ]
        elif self.delivery_method == 'post':
            steps = [
                {'key': 'pending',    'label': 'Оформлен',   'icon': 'check'},
                {'key': 'assembling', 'label': 'Собирается', 'icon': 'box'},
                {'key': 'shipped',    'label': 'Отправлено', 'icon': 'paper-plane'},
                {'key': 'delivering', 'label': 'В пути',     'icon': 'truck'},
                {'key': 'delivered',  'label': 'Доставлено', 'icon': 'home'},
            ]
        else:
            steps = [
                {'key': 'pending',    'label': 'Оформлен',        'icon': 'check'},
                {'key': 'assembling', 'label': 'Собирается',      'icon': 'box'},
                {'key': 'shipped',    'label': 'Передан курьеру', 'icon': 'truck'},
                {'key': 'delivering', 'label': 'В пути',          'icon': 'map-marker-alt'},
                {'key': 'delivered',  'label': 'Доставлен',       'icon': 'home'},
            ]

        status_order = ['pending', 'paid', 'assembling', 'shipped', 'delivering', 'delivered']
        try:
            current_idx = status_order.index(self.status)
        except ValueError:
            current_idx = 0

        step_keys = [s['key'] for s in steps]
        if self.status not in step_keys:
            for i in range(current_idx, -1, -1):
                if status_order[i] in step_keys:
                    current_idx = i
                    break

        result = []
        for step in steps:
            step_idx = status_order.index(step['key'])
            if step_idx < current_idx:
                step['state'] = 'completed'
            elif step_idx == current_idx:
                step['state'] = 'active'
            else:
                step['state'] = 'pending'
            result.append(step)

        return result

    @property
    def status_progress(self):
        steps = self.status_steps
        total = len(steps) - 1
        if total <= 0:
            return 0
        completed = sum(1 for s in steps if s['state'] == 'completed')
        active = sum(1 for s in steps if s['state'] == 'active')
        return (completed + active * 0.5) / total


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name='order_items')
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.variant.product.name} x {self.quantity}"

    @property
    def total_price(self):
        return float(self.price) * self.quantity