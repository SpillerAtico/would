from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('catalog/', views.catalog, name='catalog'),
    path('category/<slug:slug>/', views.category_detail, name='category_detail'),
    path('product/<slug:slug>/', views.product_detail, name='product_detail'),
    path('cart/', views.cart_detail, name='cart_detail'),
    path('cart/add/<int:variant_id>/', views.cart_add, name='cart_add'),
    path('cart/remove/<str:key>/', views.cart_remove, name='cart_remove'),
    path('cart/add-ajax/', views.cart_add_ajax, name='cart_add_ajax'),
    path('cart/update-ajax/', views.cart_update_ajax, name='cart_update_ajax'),
    path('cart/remove-ajax/', views.cart_remove_ajax, name='cart_remove_ajax'),
    path('cart/calculate-delivery/', views.calculate_delivery_ajax, name='calculate_delivery_ajax'),
    path('cart/suggest-address/', views.suggest_address_ajax, name='suggest_address_ajax'),
    path('cart/postal-offices/', views.postal_offices_ajax, name='postal_offices_ajax'),
    path('checkout/', views.checkout, name='checkout'),
    path('buy-now/<int:variant_id>/', views.buy_now, name='buy_now'),
    path('profile/', views.profile, name='profile'),
    path('order/<int:order_id>/', views.order_detail, name='order_detail'),
    path('order/<int:order_id>/cancel/', views.order_cancel, name='order_cancel'),
]