"""
Сигналы для отправки email-уведомлений при создании заказа.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Order


@receiver(post_save, sender=Order)
def send_order_notification(sender, instance, created, **kwargs):
    if not created:
        return

    # Email клиенту
    if instance.email:
        subject = f"Заказ #{instance.id} оформлен — would"
        message = (
            f"Здравствуйте, {instance.full_name or 'покупатель'}!\n\n"
            f"Ваш заказ #{instance.id} успешно оформлен.\n\n"
            f"Сумма товаров: {instance.total_amount} ₽\n"
            f"Доставка ({instance.delivery_distance} км): {instance.delivery_price} ₽\n"
            f"Итого: {instance.grand_total} ₽\n\n"
            f"Адрес доставки: {instance.address}\n"
            f"Телефон: {instance.phone}\n\n"
            f"Статус заказа: {instance.get_status_display()}\n\n"
            f"Мы свяжемся с вами для уточнения деталей.\n\n"
            f"С уважением,\nМагазин would"
        )
        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[instance.email],
                fail_silently=True,
            )
        except Exception as e:
            print(f"Ошибка отправки email клиенту: {e}")

    # Email админу
    admin_email = getattr(settings, 'ADMIN_EMAIL', None)
    if admin_email:
        subject = f"Новый заказ #{instance.id} — would"
        message = (
            f"Поступил новый заказ #{instance.id}\n\n"
            f"Клиент: {instance.full_name or '—'}\n"
            f"Email: {instance.email or '—'}\n"
            f"Телефон: {instance.phone}\n"
            f"Адрес: {instance.address}\n"
            f"Расстояние: {instance.delivery_distance} км\n"
            f"Доставка: {instance.delivery_price} ₽\n"
            f"Сумма товаров: {instance.total_amount} ₽\n"
            f"Итого: {instance.grand_total} ₽\n"
            f"Комментарий: {instance.comment or '—'}\n"
        )
        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[admin_email],
                fail_silently=True,
            )
        except Exception as e:
            print(f"Ошибка отправки email админу: {e}")