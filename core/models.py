from django.db import models
from django.contrib.auth.models import AbstractUser

# ======================
# USERS
# ======================
class User(AbstractUser):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, null=True, blank=True)

    class Role(models.TextChoices):
        CUSTOMER = 'customer', 'Customer'
        ADMIN = 'admin', 'Admin'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.username

# ======================
# CATEGORIES & PRODUCTS
# ======================
class Category(models.Model):
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    stock = models.IntegerField()
    description = models.TextField()
    image = models.ImageField(upload_to='products/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_sale = models.BooleanField(default=False, verbose_name='Đang khuyến mãi')
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name='Giá khuyến mãi')

    def __str__(self):
        return self.name

    def get_unique_rams(self):
        return self.variants.values_list('ram', flat=True).distinct()
    def get_unique_chips(self):
        return self.variants.values_list('chip', flat=True).distinct()
    def get_unique_colors(self):
        return self.variants.values_list('color', flat=True).distinct()

class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/')
    alt_text = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.product.name}"

class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    ram = models.CharField(max_length=50, blank=True)
    chip = models.CharField(max_length=100, blank=True)
    color = models.CharField(max_length=50, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    stock = models.IntegerField(default=0)
    sku = models.CharField(max_length=100, blank=True)
    is_sale = models.BooleanField(default=False, verbose_name='Đang khuyến mãi')
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name='Giá khuyến mãi')
    # Có thể bổ sung các trường khác như dung lượng, màn hình, ...

    def __str__(self):
        attrs = []
        if self.ram:
            attrs.append(self.ram)
        if self.chip:
            attrs.append(self.chip)
        if self.color:
            attrs.append(self.color)
        return f"{self.product.name} - {'/'.join(attrs) if attrs else 'Default'}"

# ======================
# ORDERS & ORDER ITEMS
# ======================
class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=[
        ('pending', 'Chờ xác nhận'),
        ('processing', 'Đang xử lý'),
        ('shipped', 'Đang giao'),
        ('delivered', 'Đã giao'),
        ('cancelled', 'Đã hủy')
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id} - {self.user.username}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    variant = models.ForeignKey('ProductVariant', on_delete=models.SET_NULL, null=True, blank=True)
    ram = models.CharField(max_length=50, blank=True)
    chip = models.CharField(max_length=100, blank=True)
    color = models.CharField(max_length=50, blank=True)
    sku = models.CharField(max_length=100, blank=True)
    quantity = models.IntegerField()
    price = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        if self.product:    
            return f"{self.quantity} x {self.product.name}"
        return f"{self.quantity} x (đã xóa sản phẩm)"

# ======================
# PAYMENTS
# ======================
class Payment(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Method(models.TextChoices):
        CARD = 'card', 'Card'
        MOMO = 'momo', 'MoMo'
        VNPAY = 'vnpay', 'VNPay'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Chờ xử lý'
        SUCCESS = 'success', 'Thành công'
        FAILED = 'failed', 'Thất bại'

    method = models.CharField(max_length=20, choices=Method.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment for Order #{self.order.id}"

# ======================
# SHIPPING
# ======================
class Shipping(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE)
    shipping_address = models.TextField()

    class Status(models.TextChoices):
        PENDING = 'pending', 'Chờ giao'
        SHIPPED = 'shipped', 'Đã gửi'
        DELIVERED = 'delivered', 'Đã giao'

    shipping_status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    shipping_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Shipping for Order #{self.order.id}"

# ======================
# DISCOUNTS
# ======================
class Discount(models.Model):
    code = models.CharField(max_length=50, unique=True)

    class DiscountType(models.TextChoices):
        PERCENT = 'percent', 'Phần trăm'
        FIXED = 'fixed', 'Giảm tiền cố định'

    discount_type = models.CharField(max_length=20, choices=DiscountType.choices)
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    expiry_date = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.code

class OrderDiscount(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    discount = models.ForeignKey(Discount, on_delete=models.CASCADE)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        return f"Discount {self.discount.code} for Order #{self.order.id}"

# ======================
# REVIEWS
# ======================
class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField()
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.user.username} on {self.product.name}"

# ======================
# NEWS
# ======================
class News(models.Model):
    title = models.CharField(max_length=255)
    summary = models.TextField()
    content = models.TextField()
    image = models.ImageField(upload_to='news/', null=True, blank=True)
    url = models.URLField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
