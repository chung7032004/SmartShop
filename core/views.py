from django.shortcuts import render, redirect, get_object_or_404
from .models import Product, Category, User, Order, OrderItem, News, Review, Discount, ProductImage, ProductVariant
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.decorators import user_passes_test
from django.core.mail import send_mail
from django.conf import settings
from django.utils.crypto import get_random_string
from django.utils import timezone
from django.db.models import Q
from django import forms
from decimal import Decimal
from django.contrib import messages
from django.forms import modelformset_factory, inlineformset_factory

def staff_member_required(view_func):
    return user_passes_test(lambda u: u.is_active and (getattr(u, 'is_superuser', False) or getattr(u, 'role', None) == 'admin'))(view_func)

# Trang chủ
def home(request):
    products = Product.objects.all()[:8]
    categories = Category.objects.all()
    return render(request, 'core/home.html', {
        'featured_products': products,
        'categories': categories
    })

# Chi tiết sản phẩm
def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    images = product.images.all()
    variants = product.variants.all()
    message = None
    selected_variant = None
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f"/login/?next=/products/{product_id}/")
        quantity = int(request.POST.get('quantity', 1))
        variant_id = request.POST.get('variant_id')
        cart = request.session.get('cart', {})
        if variant_id:
            key = f"{product.id}_v{variant_id}"
            selected_variant = variants.filter(id=variant_id).first()
        else:
            key = str(product.id)
        if key in cart:
            cart[key] += quantity
        else:
            cart[key] = quantity
        request.session['cart'] = cart
        message = 'Đã thêm vào giỏ hàng!'
    # Lấy variant đầu tiên làm mặc định nếu có
    if not selected_variant and variants.exists():
        selected_variant = variants.first()
    return render(request, 'core/product_detail.html', {
        'product': product,
        'message': message,
        'images': images,
        'variants': variants,
        'selected_variant': selected_variant,
    })

# Danh mục sản phẩm
def category_products(request, category_id):
    category = get_object_or_404(Category, id=category_id)
    return render(request, 'core/category_products.html', {'category': category})

# Đăng nhập
def login_view(request):
    if request.method == 'POST':
        email = request.POST['email']
        password = request.POST['password']
        user = authenticate(request, username=email, password=password)
        if user:
            login(request, user)
            # Nếu là admin/superuser thì chuyển về trang quản trị riêng, không chuyển sang /admin/
            if getattr(user, 'is_superuser', False) or getattr(user, 'role', None) == 'admin':
                return redirect('manage_products')
            else:
                return redirect('home')
        else:
            return render(request, 'core/login.html', {'error': 'Sai thông tin đăng nhập'})
    return render(request, 'core/login.html')

# Đăng ký
def register_view(request):
    if request.method == 'POST':
        email = request.POST['email']
        password = request.POST['password']
        confirm_password = request.POST.get('confirm_password')
        if password != confirm_password:
            return render(request, 'core/register.html', {'error': 'Mật khẩu xác nhận không khớp'})
        if User.objects.filter(email=email).exists():
            return render(request, 'core/register.html', {'error': 'Email đã được sử dụng'})
        User.objects.create_user(
            username=request.POST['username'],
            email=email,
            phone=request.POST.get('phone'),
            password=password
        )
        return redirect('login')
    return render(request, 'core/register.html')

# Đăng xuất
def logout_view(request):
    logout(request)
    return redirect('login')

# Thông tin tài khoản
@login_required
def profile(request):
    return render(request, 'core/profile.html')

# Liên hệ
def contact(request):
    if request.method == 'POST':
        # Xử lý lưu hỗ trợ sau
        pass
    return render(request, 'core/contact.html')

# Giỏ hàng (đơn giản để test giao diện)
@login_required
def cart(request):
    cart = request.session.get('cart', {})
    cart_items = []
    cart_total = 0
    for key, quantity in cart.items():
        # Hỗ trợ key dạng 'productid_v<variantid>' hoặc chỉ 'productid'
        if '_v' in key:
            product_id, variant_id = key.split('_v')
            try:
                product = Product.objects.get(id=product_id)
                variant = ProductVariant.objects.get(id=variant_id, product=product)
                price = variant.price
                item = {
                    'key': key,
                    'product': product,
                    'variant': variant,
                    'quantity': quantity,
                    'price': price,
                    'total_price': price * quantity
                }
                cart_items.append(item)
                cart_total += price * quantity
            except (Product.DoesNotExist, ProductVariant.DoesNotExist, ValueError):
                continue
        else:
            try:
                product = Product.objects.get(id=key)
                price = product.sale_price if product.is_sale and product.sale_price else product.price
                item = {
                    'key': key,
                    'product': product,
                    'variant': None,
                    'quantity': quantity,
                    'price': price,
                    'total_price': price * quantity
                }
                cart_items.append(item)
                cart_total += price * quantity
            except Product.DoesNotExist:
                continue
    return render(request, 'core/cart.html', {
        'cart_items': cart_items,
        'cart_total': cart_total
    })

# Đặt hàng
@login_required
def checkout(request):
    cart = request.session.get('cart', {})
    # Lấy selected_ids và quantity từ request (GET hoặc POST)
    if request.method == 'POST' and 'full_name' in request.POST:
        selected_ids = request.session.get('checkout_selected_ids', list(cart.keys()))
        quantities = request.session.get('checkout_quantities', {})
    else:
        selected_ids = request.GET.getlist('selected_products') or list(cart.keys())
        request.session['checkout_selected_ids'] = selected_ids
        quantities = {}
        for pid in selected_ids:
            qty = request.GET.get(f'quantity_{pid}')
            try:
                qty = int(qty)
                if qty > 0:
                    quantities[pid] = qty
            except:
                pass
        request.session['checkout_quantities'] = quantities
    cart_items = []
    cart_total = 0
    user_info = request.session.get('checkout_user_info', {})
    if request.method == 'POST' and 'full_name' in request.POST:
        user_info = {
            'full_name': request.POST.get('full_name', ''),
            'phone': request.POST.get('phone', ''),
            'address': request.POST.get('address', ''),
            'note': request.POST.get('note', ''),
            'payment_method': request.POST.get('payment_method', ''),
        }
        request.session['checkout_user_info'] = user_info
        # --- Lưu đơn hàng vào database ---
        order_items = []
        total_price = 0
        for key in selected_ids:
            quantity = quantities.get(key) or cart.get(str(key), 0)
            if '_v' in key:
                product_id, variant_id = key.split('_v')
                try:
                    product = Product.objects.get(id=product_id)
                    variant = ProductVariant.objects.get(id=variant_id, product=product)
                    price = variant.price
                    item_total = price * quantity
                    order_items.append({'product': product, 'variant': variant, 'quantity': quantity, 'price': price})
                    total_price += item_total
                except (Product.DoesNotExist, ProductVariant.DoesNotExist, ValueError):
                    continue
            else:
                try:
                    product = Product.objects.get(id=key)
                    price = product.sale_price if product.is_sale and product.sale_price else product.price
                    item_total = price * quantity
                    order_items.append({'product': product, 'variant': None, 'quantity': quantity, 'price': price})
                    total_price += item_total
                except Product.DoesNotExist:
                    continue
        order = Order.objects.create(
            user=request.user,
            total_price=total_price,
            status='pending',
        )
        for item in order_items:
            if item['variant']:
                OrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    variant=item['variant'],
                    ram=item['variant'].ram,
                    chip=item['variant'].chip,
                    color=item['variant'].color,
                    sku=item['variant'].sku,
                    quantity=item['quantity'],
                    price=item['price'],
                )
            else:
                OrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    quantity=item['quantity'],
                    price=item['price'],
                )
        # Xóa các sản phẩm đã đặt khỏi giỏ hàng (session)
        for item in order_items:
            pid = str(item['product'].id)
            if item['variant']:
                key = f"{pid}_v{item['variant'].id}"
            else:
                key = pid
            if key in cart:
                del cart[key]
        request.session['cart'] = cart
        # Xóa session tạm
        request.session.pop('checkout_selected_ids', None)
        request.session.pop('checkout_quantities', None)
        return redirect('user_orders')
    # Hiển thị lại thông tin checkout nếu GET hoặc lỗi
    for key in selected_ids:
        quantity = quantities.get(key) or cart.get(str(key), 0)
        if '_v' in key:
            product_id, variant_id = key.split('_v')
            try:
                product = Product.objects.get(id=product_id)
                variant = ProductVariant.objects.get(id=variant_id, product=product)
                # Tính giá thấp nhất cho biến thể
                if variant.is_sale and variant.sale_price and variant.sale_price < variant.price:
                    real_price = variant.sale_price
                elif product.is_sale and product.sale_price and product.sale_price < variant.price:
                    real_price = product.sale_price
                else:
                    real_price = variant.price
                total_price = real_price * quantity
                cart_items.append({
                    'key': key,
                    'product': product,
                    'variant': variant,
                    'quantity': quantity,
                    'price': real_price,
                    'total_price': total_price
                })
                cart_total += total_price
            except (Product.DoesNotExist, ProductVariant.DoesNotExist, ValueError):
                continue
        else:
            try:
                product = Product.objects.get(id=key)
                if product.is_sale and product.sale_price and product.sale_price < product.price:
                    real_price = product.sale_price
                else:
                    real_price = product.price
                total_price = real_price * quantity
                cart_items.append({
                    'key': key,
                    'product': product,
                    'variant': None,
                    'quantity': quantity,
                    'price': real_price,
                    'total_price': total_price
                })
                cart_total += total_price
            except Product.DoesNotExist:
                pass
    return render(request, 'core/checkout.html', {
        'cart_items': cart_items,
        'cart_total': cart_total,
        'user_info': user_info
    })

# Quên mật khẩu
def forgot_password(request):
    message = None
    step = 1
    email = ''
    if request.method == 'POST':
        if 'email' in request.POST:
            email = request.POST.get('email')
            user = User.objects.filter(email=email).first()
            if user:
                step = 2
            else:
                message = 'Email không tồn tại trong hệ thống.'
        elif 'password' in request.POST and 'confirm_password' in request.POST:
            email = request.POST.get('reset_email')
            user = User.objects.filter(email=email).first()
            password = request.POST.get('password')
            confirm_password = request.POST.get('confirm_password')
            if password != confirm_password:
                message = 'Mật khẩu xác nhận không khớp.'
                step = 2
            elif user:
                user.set_password(password)
                user.save()
                message = 'Đặt lại mật khẩu thành công. Bạn có thể đăng nhập.'
                step = 3
            else:
                message = 'Có lỗi xảy ra. Vui lòng thử lại.'
                step = 1
    context = {'message': message, 'step': step, 'email': email}
    return render(request, 'core/forgot_password.html', context)

def product_list(request):
    products = Product.objects.all()
    return render(request, 'core/product_list.html', {'products': products})

def search(request):
    query = request.GET.get('q', '')
    products = []
    if query:
        products = Product.objects.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )
    return render(request, 'core/product_list.html', {'products': products, 'search_query': query})

@login_required
def user_orders(request):
    orders = request.user.orders.all().order_by('-created_at')
    return render(request, 'core/user_orders.html', {'orders': orders})

def remove_from_cart(request, key):
    cart = request.session.get('cart', {})
    key_str = str(key)
    if key_str in cart:
        del cart[key_str]
        request.session['cart'] = cart
    return redirect('cart')

def sale_products(request):
    # Giả sử sản phẩm khuyến mãi là những sản phẩm có trường 'is_sale' hoặc giảm giá (ở đây chọn ngẫu nhiên 8 sản phẩm)
    products = Product.objects.order_by('?')[:8]
    return render(request, 'core/sale_products.html', {'products': products})

def news(request):
    news_list = News.objects.order_by('-created_at')
    return render(request, 'core/news.html', {'news_list': news_list})

@staff_member_required
def manage_products(request):
    categories = Category.objects.all()
    category_id = request.GET.get('category', '')
    products = Product.objects.all().order_by('-created_at')
    if category_id:
        products = products.filter(category_id=category_id)
    if request.method == 'POST':
        selected_ids = request.POST.getlist('selected_products')
        sale_percent = request.POST.get('sale_percent')
        if not selected_ids or not sale_percent:
            messages.error(request, 'Vui lòng chọn sản phẩm và nhập % giảm giá.')
        else:
            try:
                sale_percent = float(sale_percent)
                if sale_percent <= 0 or sale_percent >= 100:
                    raise ValueError
                updated_count = 0
                for pid in selected_ids:
                    try:
                        product = Product.objects.get(id=pid)
                        product.is_sale = True
                        # Tính giá sale đúng kiểu Decimal
                        sale_price = Decimal(product.price) * Decimal(1 - sale_percent / 100)
                        product.sale_price = sale_price.quantize(Decimal('0.01'))
                        product.save()
                        updated_count += 1
                    except Product.DoesNotExist:
                        continue
                messages.success(request, f'Đã áp dụng khuyến mãi cho {updated_count} sản phẩm.')
            except Exception:
                messages.error(request, 'Giá trị % giảm giá không hợp lệ.')
        # Sau khi xử lý, reload lại danh sách sản phẩm
        products = Product.objects.all().order_by('-created_at')
        if category_id:
            products = products.filter(category_id=category_id)
    return render(request, 'core/manage_products.html', {
        'products': products,
        'categories': categories,
        'category_id': category_id
    })

class OrderStatusForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        instance = kwargs.get('instance')
        super().__init__(*args, **kwargs)
        self.fields['status'].widget.attrs.update({'class': 'form-select'})
        # Lấy trạng thái hiện tại của đơn hàng
        current = instance.status if instance else None
        allowed = []
        if current == 'pending':
            allowed = [
                ('processing', 'Đang xử lý'),
                ('cancelled', 'Đã hủy')
            ]
        elif current == 'processing':
            allowed = [
                ('shipped', 'Đang giao'),
                ('cancelled', 'Đã hủy')
            ]
        elif current == 'shipped':
            allowed = [
                ('delivered', 'Đã giao')
            ]
        else:
            allowed = []  # delivered/cancelled không cho đổi nữa
        # Luôn hiển thị trạng thái hiện tại (disabled)
        choices = []
        if current:
            current_label = dict(self.fields['status'].choices).get(current, current)
            choices.append((current, current_label))
        choices += allowed
        self.fields['status'].choices = choices
        # Nếu không có allowed, disable field
        if not allowed:
            self.fields['status'].disabled = True
    class Meta:
        model = Order
        fields = ['status']
        labels = {'status': 'Trạng thái'}

@staff_member_required
def manage_orders(request):
    status_filter = request.GET.get('status', '')
    orders = Order.objects.all().order_by('-created_at')
    if status_filter:
        orders = orders.filter(status=status_filter)
    statuses = Order._meta.get_field('status').choices
    return render(request, 'core/manage_orders.html', {
        'orders': orders,
        'statuses': statuses,
        'status_filter': status_filter
    })

@staff_member_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    if request.method == 'POST':
        form = OrderStatusForm(request.POST, instance=order)
        if form.is_valid():
            form.save()
            return redirect('manage_orders')
    else:
        form = OrderStatusForm(instance=order)
    # Tính sẵn thành tiền từng item
    order_items = []
    for item in order.items.all():
        total = item.quantity * item.price
        order_items.append({
            'product': item.product,
            'quantity': item.quantity,
            'price': item.price,
            'total': total,
            'ram': item.ram,
            'chip': item.chip,
            'color': item.color,
            'sku': item.sku,
            'variant': item.variant,
        })
    return render(request, 'core/order_detail.html', {'order': order, 'form': form, 'order_items': order_items})

@staff_member_required
def order_delete(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    if request.method == 'POST':
        order.delete()
        return redirect('manage_orders')
    return render(request, 'core/confirm_delete.html', {'object': order, 'type': 'đơn hàng'})

@staff_member_required
def manage_users(request):
    users = User.objects.all().order_by('-date_joined')
    return render(request, 'core/manage_users.html', {'users': users})

@staff_member_required
def manage_reviews(request):
    reviews = Review.objects.select_related('product', 'user').order_by('-created_at')
    return render(request, 'core/manage_reviews.html', {'reviews': reviews})

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'category', 'price', 'stock', 'description', 'image', 'is_sale', 'sale_price']
        labels = {
            'name': 'Tên sản phẩm',
            'category': 'Danh mục',
            'price': 'Giá gốc',
            'stock': 'Tồn kho',
            'description': 'Mô tả',
            'image': 'Ảnh',
            'is_sale': 'Đang khuyến mãi',
            'sale_price': 'Giá khuyến mãi',
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'stock': forms.NumberInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'is_sale': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'sale_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }

@staff_member_required
def add_product(request):
    ProductImageFormSet = modelformset_factory(ProductImage, fields=("image", "alt_text"), extra=3, can_delete=True)
    ProductVariantFormSet = inlineformset_factory(Product, ProductVariant, fields=("ram", "chip", "color", "price", "stock", "sku"), extra=1, can_delete=True)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        formset = ProductImageFormSet(request.POST, request.FILES, queryset=ProductImage.objects.none())
        formset_variant = ProductVariantFormSet(request.POST)
        if form.is_valid() and formset.is_valid() and formset_variant.is_valid():
            product = form.save()
            for img_form in formset:
                if img_form.cleaned_data and img_form.cleaned_data.get('image'):
                    img = img_form.save(commit=False)
                    img.product = product
                    img.save()
            formset_variant.instance = product  # Đảm bảo gán instance trước khi save
            formset_variant.save()
            return redirect('manage_products')
        else:
            # Nếu có lỗi, truyền lại formset_variant (có lỗi) về template
            return render(request, 'core/product_form.html', {
                'form': form,
                'is_edit': False,
                'formset': formset,
                'formset_variant': formset_variant
            })
    else:
        form = ProductForm()
        formset = ProductImageFormSet(queryset=ProductImage.objects.none())
        formset_variant = ProductVariantFormSet()
    return render(request, 'core/product_form.html', {'form': form, 'is_edit': False, 'formset': formset, 'formset_variant': formset_variant})

@staff_member_required
def edit_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    ProductImageFormSet = modelformset_factory(ProductImage, fields=("image", "alt_text"), extra=2, can_delete=True)
    ProductVariantFormSet = inlineformset_factory(Product, ProductVariant, fields=("ram", "chip", "color", "price", "stock", "sku"), extra=1, can_delete=True)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        formset = ProductImageFormSet(request.POST, request.FILES, queryset=ProductImage.objects.filter(product=product))
        ProductVariantFormSet = inlineformset_factory(Product, ProductVariant, fields=("ram", "chip", "color", "price", "stock", "sku"), extra=1, can_delete=True)
        formset_variant = ProductVariantFormSet(request.POST, instance=product)
        if form.is_valid() and formset.is_valid() and formset_variant.is_valid():
            form.save()
            for img_form in formset:
                if img_form.cleaned_data:
                    if img_form.cleaned_data.get('DELETE') and img_form.instance.pk:
                        img_form.instance.delete()
                    elif img_form.cleaned_data.get('image'):
                        img = img_form.save(commit=False)
                        img.product = product
                        img.save()
            formset_variant.save()
            return redirect('manage_products')
        else:
            return render(request, 'core/product_form.html', {
                'form': form,
                'is_edit': True,
                'product': product,
                'formset': formset,
                'formset_variant': formset_variant
            })
    else:
        form = ProductForm(instance=product)
        formset = ProductImageFormSet(queryset=ProductImage.objects.filter(product=product))
        ProductVariantFormSet = inlineformset_factory(Product, ProductVariant, fields=("ram", "chip", "color", "price", "stock", "sku"), extra=1, can_delete=True)
        formset_variant = ProductVariantFormSet(instance=product)
    return render(request, 'core/product_form.html', {'form': form, 'is_edit': True, 'product': product, 'formset': formset, 'formset_variant': formset_variant})

@staff_member_required
def delete_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method == 'POST':
        product.delete()
        return redirect('manage_products')
    return render(request, 'core/confirm_delete.html', {'object': product, 'type': 'sản phẩm'})

@staff_member_required
def edit_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        form = UserEditForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            return redirect('manage_users')
    else:
        form = UserEditForm(instance=user)
    return render(request, 'core/user_form.html', {'form': form, 'user_obj': user})

@staff_member_required
def delete_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        user.delete()
        return redirect('manage_users')
    return render(request, 'core/confirm_delete.html', {'object': user, 'type': 'người dùng'})

class UserEditForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ['username', 'email', 'phone']:
            self.fields[field].widget.attrs.update({'class': 'form-control'})
    class Meta:
        model = User
        fields = ['username', 'email', 'phone', 'role']
        labels = {
            'username': 'Tên đăng nhập',
            'email': 'Email',
            'phone': 'Điện thoại',
            'role': 'Vai trò',
        }
        widgets = {
            'role': forms.Select(attrs={'class': 'form-select'}),
        }

from django.contrib.auth.decorators import login_required

@login_required
def add_review(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    delivered_orders = Order.objects.filter(user=request.user, status='delivered', items__product=product).distinct()
    if not delivered_orders.exists():
        return render(request, 'core/review_denied.html', {'product': product})
    # Kiểm tra nếu đã đánh giá rồi thì chỉ hiển thị lại
    existing_review = Review.objects.filter(user=request.user, product=product).first()
    if existing_review:
        return render(request, 'core/review_form.html', {
            'form': None,
            'product': product,
            'existing_review': existing_review
        })
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            review.product = product
            review.save()
            return redirect('product_detail', product_id=product.id)
    else:
        form = ReviewForm()
    return render(request, 'core/review_form.html', {'form': form, 'product': product})

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']
        labels = {
            'rating': 'Đánh giá (sao)',
            'comment': 'Nhận xét',
        }
        widgets = {
            'rating': forms.Select(choices=[(i, f'{i} sao') for i in range(1, 6)], attrs={'class': 'form-select'}),
            'comment': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }

@staff_member_required
def manage_news(request):
    news_list = News.objects.order_by('-created_at')
    return render(request, 'core/manage_news.html', {'news_list': news_list})

@staff_member_required
def add_news(request):
    if request.method == 'POST':
        form = NewsForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('manage_news')
    else:
        form = NewsForm()
    return render(request, 'core/news_form.html', {'form': form, 'is_edit': False})

@staff_member_required
def edit_news(request, news_id):
    news = get_object_or_404(News, id=news_id)
    if request.method == 'POST':
        form = NewsForm(request.POST, request.FILES, instance=news)
        if form.is_valid():
            form.save()
            return redirect('manage_news')
    else:
        form = NewsForm(instance=news)
    return render(request, 'core/news_form.html', {'form': form, 'is_edit': True, 'news': news})

@staff_member_required
def delete_news(request, news_id):
    news = get_object_or_404(News, id=news_id)
    if request.method == 'POST':
        news.delete()
        return redirect('manage_news')
    return render(request, 'core/confirm_delete.html', {'object': news, 'type': 'tin tức'})

class NewsForm(forms.ModelForm):
    class Meta:
        model = News
        fields = ['title', 'summary', 'content', 'image']
        labels = {
            'title': 'Tiêu đề',
            'summary': 'Tóm tắt',
            'content': 'Nội dung',
            'image': 'Ảnh',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'summary': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 6}),
        }

def news_detail(request, news_id):
    news = get_object_or_404(News, id=news_id)
    return render(request, 'core/news_detail.html', {'news': news})

@staff_member_required
def manage_discounts(request):
    discounts = Discount.objects.order_by('-created_at')
    return render(request, 'core/manage_discounts.html', {'discounts': discounts})

@staff_member_required
def add_discount(request):
    if request.method == 'POST':
        form = DiscountForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('manage_discounts')
    else:
        form = DiscountForm()
    return render(request, 'core/discount_form.html', {'form': form, 'is_edit': False})

@staff_member_required
def edit_discount(request, discount_id):
    discount = get_object_or_404(Discount, id=discount_id)
    if request.method == 'POST':
        form = DiscountForm(request.POST, instance=discount)
        if form.is_valid():
            form.save()
            return redirect('manage_discounts')
    else:
        form = DiscountForm(instance=discount)
    return render(request, 'core/discount_form.html', {'form': form, 'is_edit': True, 'discount': discount})

@staff_member_required
def delete_discount(request, discount_id):
    discount = get_object_or_404(Discount, id=discount_id)
    if request.method == 'POST':
        discount.delete()
        return redirect('manage_discounts')
    return render(request, 'core/confirm_delete.html', {'object': discount, 'type': 'mã khuyến mãi'})

class DiscountForm(forms.ModelForm):
    class Meta:
        model = Discount
        fields = ['code', 'discount_type', 'discount_value', 'expiry_date']
        labels = {
            'code': 'Mã khuyến mãi',
            'discount_type': 'Loại giảm giá',
            'discount_value': 'Giá trị',
            'expiry_date': 'Ngày hết hạn',
        }
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'discount_type': forms.Select(attrs={'class': 'form-select'}),
            'discount_value': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'expiry_date': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
        }
