from django.db import models
from django.urls import reverse
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.text import slugify


class Tag(models.Model):
    name = models.CharField("Название тега", max_length=100, unique=True)
    slug = models.SlugField("Slug", unique=True, blank=True)

    class Meta:
        verbose_name = "Тег"
        verbose_name_plural = "Теги"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Category(models.Model):
    name = models.CharField("Название", max_length=100)
    slug = models.SlugField("Slug", unique=True)
    image = models.ImageField("Изображение", upload_to='categories/', blank=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def __str__(self):
        return self.name


class ProductType(models.Model):
    TYPE_CHOICES = [
        ('material', 'Материал'),
        ('shape', 'Форма'),
    ]
    name = models.CharField("Название", max_length=100)
    slug = models.SlugField("Slug", unique=True, blank=True)
    type = models.CharField("Тип", max_length=20, choices=TYPE_CHOICES)

    class Meta:
        verbose_name = "Тип товара"
        verbose_name_plural = "Типы товаров"
        unique_together = ('name', 'type')

    def __str__(self):
        return f"{self.get_type_display()}: {self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products', verbose_name="Категория")
    name = models.CharField("Название", max_length=200)
    slug = models.SlugField("Slug", unique=True, blank=True)
    description = models.TextField("Описание")
    price = models.DecimalField("Цена", max_digits=10, decimal_places=2)
    discount_price = models.DecimalField("Цена со скидкой", max_digits=10, decimal_places=2, blank=True, null=True)
    available = models.BooleanField("В наличии", default=True)
    created = models.DateTimeField(auto_now_add=True)
    brand = models.CharField("Бренд", max_length=100, blank=True)

    tags = models.ManyToManyField(Tag, blank=True, verbose_name="Метки", related_name='products')
    product_types = models.ManyToManyField(ProductType, blank=True, verbose_name="Характеристики", related_name='products')

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ['-created']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('product_detail', args=[self.slug])

    @property
    def final_price(self):
        return self.discount_price if self.discount_price else self.price

    @property
    def discount_percent(self):
        if self.discount_price and self.price:
            return round((self.price - self.discount_price) / self.price * 100)
        return 0

    @property
    def preview_image_1(self):
        img = self.images.filter(is_preview=True).first()
        return img.image.url if img else None

    @property
    def preview_image_2(self):
        img = self.images.filter(is_preview=True)[1:2].first()
        return img.image.url if img else self.preview_image_1

    @property
    def detail_images(self):
        return self.images.all()[:3]

    @property
    def main_detail_image(self):
        img = self.images.filter(is_main=True).first()
        if img:
            return img.image.url
        return self.preview_image_1

    @property
    def material(self):
        pt = self.product_types.filter(type='material').first()
        return pt.name if pt else None

    @property
    def shape(self):
        pt = self.product_types.filter(type='shape').first()
        return pt.name if pt else None


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images', verbose_name="Товар")
    image = models.ImageField("Изображение", upload_to='products/')
    is_main = models.BooleanField("Основное фото", default=False)
    is_preview = models.BooleanField("Превью", default=False)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Фотография товара"
        verbose_name_plural = "Фотографии товаров"
        ordering = ['order', 'id']

    def __str__(self):
        return f"Фото {self.id} для {self.product.name}"


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants', verbose_name="Товар")
    color = models.CharField("Цвет", max_length=50)
    size = models.CharField("Размер/Тип", max_length=50, blank=True)
    stock = models.PositiveIntegerField("Остаток", default=10)
    image = models.ImageField("Фото вариации", upload_to='variants/', blank=True)
    price_modifier = models.DecimalField(
        "Надбавка к цене",
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Например: +500 за Gold, +1500 за Titanium"
    )

    def __str__(self):
        return f"{self.product.name} — {self.color} {self.size}"

    @property
    def final_price(self):
        """Цена варианта = цена товара + надбавка."""
        return float(self.product.final_price) + float(self.price_modifier)


@receiver(post_save, sender=Product)
def create_default_variant(sender, instance, created, **kwargs):
    if created and not instance.variants.exists():
        ProductVariant.objects.create(
            product=instance,
            color="Стандарт",
            size="Универсальный",
            stock=10
        )