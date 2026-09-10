from django.contrib import admin
from .models import Category, Product, ProductVariant, ProductImage, Tag, ProductType


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3
    fields = ['image', 'is_main', 'is_preview', 'order']
    verbose_name = "Фотография"
    verbose_name_plural = "Фотографии (2 для превью + 1 для страницы товара)"


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'brand', 'price', 'discount_price', 'available', 'created']
    list_filter = ['category', 'available', 'tags', 'brand']
    search_fields = ['name', 'description', 'brand']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductImageInline, ProductVariantInline]
    filter_horizontal = ['tags', 'product_types']

    fieldsets = (
        ('Основное', {
            'fields': ('category', 'name', 'slug', 'description', 'brand')
        }),
        ('Цена', {
            'fields': ('price', 'discount_price')
        }),
        ('Статус', {
            'fields': ('available',)
        }),
        ('Метки и характеристики', {
            'fields': ('tags', 'product_types')
        }),
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(ProductType)
class ProductTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'type', 'slug']
    list_filter = ['type']
    prepopulated_fields = {'slug': ('name',)}