from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, Category, Product,
    Order, OrderItem,
    Payment, Shipping,
    Discount, OrderDiscount,
    Review, News,
    ProductImage
)

# Tùy biến admin cho User
class UserAdmin(BaseUserAdmin):
    list_display = ('id', 'username', 'email', 'phone', 'role', 'is_active', 'last_login')
    list_filter = ('role', 'is_active', 'is_staff')
    search_fields = ('username', 'email', 'phone')
    ordering = ('-date_joined',)
    fieldsets = BaseUserAdmin.fieldsets + (
        (None, {'fields': ('role', 'phone')}),
    )

# Admin cho Category
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_at')
    search_fields = ('name',)

# Inline cho ProductImage trong Product
class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1

# Admin cho Product
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'price', 'stock', 'created_at')
    list_filter = ('category',)
    search_fields = ('name',)
    ordering = ('-created_at',)
    inlines = [ProductImageInline]

# Inline cho OrderItem trong Order
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

# Admin cho Order
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'status', 'total_price', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('user__username', 'user__email')
    ordering = ('-created_at',)
    inlines = []

# Admin cho Payment
@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'amount', 'method', 'status', 'created_at')
    list_filter = ('method', 'status')

# Admin cho Shipping
@admin.register(Shipping)
class ShippingAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'shipping_status', 'shipping_date', 'created_at')
    list_filter = ('shipping_status',)

# Admin cho Discount
@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'discount_type', 'discount_value', 'expiry_date')
    search_fields = ('code',)
    list_filter = ('discount_type',)

# Admin cho OrderDiscount
@admin.register(OrderDiscount)
class OrderDiscountAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'discount', 'discount_amount')

# Admin cho Review
@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'product', 'user', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('user__username', 'product__name')
    ordering = ('-created_at',)

# Admin cho News
@admin.register(News)
class NewsAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'created_at')
    search_fields = ('title',)
    list_filter = ('created_at',)
    ordering = ('-created_at',)

# Đăng ký lại User với UserAdmin tùy chỉnh
admin.site.register(User, UserAdmin)
