from django.core.management.base import BaseCommand
from core.models import Category, Product
import random

class Command(BaseCommand):
    help = 'Tạo dữ liệu mẫu cho danh mục và sản phẩm'

    def handle(self, *args, **kwargs):
        # Xóa dữ liệu cũ
        Product.objects.all().delete()
        Category.objects.all().delete()

        # Tạo danh mục
        categories = []
        ten_danh_muc = ['Laptop', 'Điện thoại', 'Phụ kiện', 'Máy tính bảng', 'Thiết bị mạng']
        for name in ten_danh_muc:
            cat = Category.objects.create(name=name)
            categories.append(cat)
        self.stdout.write(self.style.SUCCESS(f'Đã tạo {len(categories)} danh mục'))

        # Tạo sản phẩm ngẫu nhiên
        for i in range(20):
            category = random.choice(categories)
            product = Product.objects.create(
                name=f'Sản phẩm {i+1}',
                category=category,
                price=random.randint(1000000, 20000000),
                stock=random.randint(5, 50),
                description='Mô tả sản phẩm mẫu...',
                image_url='https://via.placeholder.com/300x200.png?text=SmartShop'
            )
        self.stdout.write(self.style.SUCCESS('Đã tạo 20 sản phẩm ngẫu nhiên'))
