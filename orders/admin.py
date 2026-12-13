from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['variant', 'quantity', 'price']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'full_name', 'phone', 'delivery_method', 'payment_method', 'status', 'total_amount', 'created_at']
    list_filter = ['status', 'delivery_method', 'payment_method', 'created_at']
    search_fields = ['id', 'full_name', 'phone', 'email']
    inlines = [OrderItemInline]
    readonly_fields = ['created_at']
    list_editable = ['status']
    date_hierarchy = 'created_at'

    fieldsets = (
        ('Клиент', {
            'fields': ('user', 'full_name', 'email', 'phone', 'created_at')
        }),
        ('Доставка', {
            'fields': ('delivery_method', 'address', 'delivery_price', 'delivery_distance',
                       'delivery_lat', 'delivery_lon', 'delivery_postal_code',
                       'apartment', 'entrance', 'floor', 'intercom',
                       'delivery_date', 'delivery_time', 'leave_at_door')
        }),
        ('Оплата', {
            'fields': ('payment_method', 'status', 'total_amount')
        }),
        ('Дополнительно', {
            'fields': ('comment',)
        }),
    )