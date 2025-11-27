from django.shortcuts import render, redirect
from appHygieCart.models import *
import random
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth.models import auth
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
import string
from datetime import date
import json
from django.utils.html import strip_tags
import os
from decimal import Decimal
from django.db.models.functions import TruncMonth
from datetime import datetime, timedelta
from django.db.models import Sum
from django.http import HttpResponse
from django.urls import reverse
from django.db.models import Q
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
import re
from django.core.mail import EmailMessage
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils.timezone import localtime

# Create your views here.
def index(request):
    role = Role.objects.all().order_by('-role_name')
    return render(request, 'Index.html', {'role': role})


def about(request):
    role = Role.objects.all().order_by('-role_name')
    return render(request, 'About.html', {'role': role})


def news(request):
    role = Role.objects.all().order_by('-role_name')
    return render(request, 'News.html', {'role': role})


def blog(request):
    role = Role.objects.all().order_by('-role_name')
    return render(request, 'Blog.html', {'role': role})

def registration(request, id):
    customer_phones = list(Customer.objects.values_list("phone", flat=True))
    dealer_phones = list(Dealer.objects.values_list("phone", flat=True))
    hub_phones = list(Hub.objects.values_list("phone", flat=True))
    branch_phones = list(Branch.objects.values_list("phone", flat=True))
    delivery_agent_phones = list(DeliveryAgent.objects.values_list("phone", flat=True))
    existing_phones = customer_phones + dealer_phones + hub_phones + branch_phones + delivery_agent_phones
    existing_usernames = list(User.objects.values_list("username", flat=True))
    existing_emails = list(User.objects.values_list("email", flat=True))
    role = Role.objects.all().order_by('-role_name')
    role_obj = Role.objects.get(id=id)
    if request.method == 'POST':
        name = request.POST.get('name', '')
        username = request.POST.get('username', '')
        email = request.POST.get('email', '')
        phone = request.POST.get('phone', '')
        address = request.POST.get('address', '')
        age = request.POST.get('age', '')
        photo = request.FILES.get('photo', '')
        userObj = User.objects.create(
            username=username,
            email=email
        )
        if role_obj.role_name == 'Customer':
            Customer.objects.create(
                name=name,
                phone=phone,
                address=address,
                age=age,
                photo=photo,
                user=userObj
            )
            password = str(random.randint(100000, 999999))
            userObj.set_password(password)
            userObj.save()
            send_mail(
                    'Registration successful!',
                    f'Username : {userObj.username}\nPassword : {password}\nEmail : {userObj.email}',
                    settings.EMAIL_HOST_USER,
                    {userObj.email}
                )
            messages.success(request, "Registration successful! We've sent your password to your email.")
        else:
            Dealer.objects.create(
                name=name,
                phone=phone,
                address=address,
                age=age,
                photo=photo,
                user=userObj
            )
            messages.success(request, "Registration successful! Please wait for admin approval.")
        return redirect('login_page')
    return render(request, 'Registration.html', {"existing_usernames": existing_usernames, 'existing_emails': existing_emails, 'existing_phones': existing_phones, 'role': role, 'role_obj': role_obj})


def login_page(request):
    role = Role.objects.all().order_by('-role_name')
    if request.method == "POST":
        username = request.POST.get('username','')
        password = request.POST.get('password', '')
        if username and password:
            userObj = auth.authenticate(username=username, password=password)
            if userObj:
                auth.login(request, userObj)
                if userObj.is_staff:
                    return redirect('dashboard_admin')
                elif hasattr(userObj, 'dealer'):
                    request.session["dealer_id"] = userObj.id
                    return redirect('dashboard_dealer')
                elif hasattr(userObj, 'hub'):
                    request.session["hub_id"] = userObj.id
                    return redirect('dashboard_hub')
                elif hasattr(userObj, 'branch'):
                    request.session["branch_id"] = userObj.id
                    return redirect('dashboard_branch')
                elif hasattr(userObj, 'delivery_agent'):
                    request.session["delivery_agent_id"] = userObj.id
                    return redirect('dashboard_delivery_agent')
                else:
                    request.session["user_id"] = userObj.id
                    return redirect('dashboard_customer')
            else:
                messages.warning(request, 'Invalid username or password')
                return redirect('login_page')
        else:
            messages.warning(request, 'Invalid username or password')
            return redirect('login_page')
    return render(request, 'LoginPage.html', {'role': role})


def dashboard_customer(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            recommended_products = []
            latest_products = Product.objects.all().order_by('-id')[:6]
            try:
                user = User.objects.get(id=user_id)
                customer = Customer.objects.get(user=user)
                history = (
                    SearchHistory.objects.filter(customer=customer)
                    .order_by('-searched_at')[:6]
                )
                recommended_products = [h.product for h in history]
            except (User.DoesNotExist, Customer.DoesNotExist):
                pass
            products_to_show = recommended_products if recommended_products else latest_products
            favorite_ids = Favorite.objects.filter(customer=customer).values_list('product__id', flat=True)
            existing_emails = list(Subscription.objects.values_list("email", flat=True))
            if request.method == 'POST':
                email = request.POST['email']
                Subscription.objects.create(
                    email=email,
                    customer=customer
                )
                success_url = reverse('dashboard_customer')
                return HttpResponse(
                    f"<script>alert('Subscription successful.');"
                    f"window.location.href = '{success_url}';</script>"
                )
            return render(request, 'DashboardCustomer.html', {'cart_item_count': cart_item_count, 'recommended_products': products_to_show, 'favorite_ids': favorite_ids, 'existing_emails': existing_emails})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')


def logout_user(request):
    auth.logout(request)
    return redirect('login_page')


def dashboard_admin(request):
    if request.user.is_authenticated and request.user.is_staff:
        bar_labels = []
        bar_data = []
        for category in Category.objects.all():
            bar_labels.append(category.name)
            total_quantity = Purchase.objects.filter(product__category=category).aggregate(Sum('quantity'))['quantity__sum'] or 0
            bar_data.append(total_quantity)
        five_months_ago = datetime.now() - timedelta(days=150)
        monthly_sales = (Purchase.objects
                         .filter(created_at__gte=five_months_ago)
                         .annotate(month=TruncMonth('created_at'))
                         .values('month')
                         .annotate(total=Sum('quantity'))
                         .order_by('month'))
        line_labels = [entry['month'].strftime('%b') for entry in monthly_sales]
        line_data = [entry['total'] for entry in monthly_sales]
        pie_data_raw = (Product.objects
                        .values('category__name')
                        .annotate(total=Sum('stock')))
        pie_labels = [item['category__name'] for item in pie_data_raw]
        pie_data = [item['total'] for item in pie_data_raw]
        doughnut_data_raw = (Purchase.objects
                             .values('payment_option')
                             .annotate(total=Sum('quantity')))
        doughnut_labels = [item['payment_option'] for item in doughnut_data_raw]
        doughnut_data = [item['total'] for item in doughnut_data_raw]
        context = {
            'bar_labels': bar_labels,
            'bar_data': bar_data,
            'line_labels': line_labels,
            'line_data': line_data,
            'pie_labels': pie_labels,
            'pie_data': pie_data,
            'doughnut_labels': doughnut_labels,
            'doughnut_data': doughnut_data,
        }
        return render(request, 'DashboardAdmin.html', context)
    else:
        return redirect('login_page')


def add_category(request):
    if request.user.is_authenticated and request.user.is_staff:
        existing_categories = list(Category.objects.values_list("name", flat=True))
        if request.method == "POST":
            name = request.POST['name']
            description = request.POST.get('description','')
            image = request.FILES.get('image','')
            Category.objects.create(
                name=name,
                description=description,
                image=image
            )
            messages.success(request, 'Category added successfully.')
            return redirect('add_category')
        return render(request, 'AddCategory.html', {'existing_categories': existing_categories})
    else:
        return redirect('login_page')


def view_category(request):
    if request.user.is_authenticated and request.user.is_staff:
        category = Category.objects.all().order_by('-id')
        return render(request, 'ViewCategory.html', {'category': category})
    else:
        return redirect('login_page')


def delete_category(request, id):
    if request.user.is_authenticated and request.user.is_staff:
        category = Category.objects.filter(id=id).first()
        if category:
            if category.image and os.path.isfile(category.image.path):
                os.remove(category.image.path)
            category.delete()
        messages.success(request, 'Category deleted successfully.')
        return redirect('view_category')
    else:
        return redirect('login_page')


def edit_category(request, id):
    if request.user.is_authenticated and request.user.is_staff:
        category = Category.objects.filter(id=id).first()
        existing_categories = list(Category.objects.values_list("name", flat=True).exclude(id=id))
        if request.method == 'POST':
            name = request.POST['name']
            description = request.POST.get('description','')
            image = request.FILES.get('image','')
            category.name = name
            category.save()
            category.description = description
            category.save()
            if image:
                if category.image and os.path.isfile(category.image.path):
                    os.remove(category.image.path)
                category.image = image
                category.save()
            messages.success(request, 'Category edited successfully.')
            return redirect('view_category')
        return render(request, 'EditCategory.html', {'category': category, 'existing_categories': existing_categories})
    else:
        return redirect('login_page')


def add_product(request):
    if request.user.is_authenticated and request.user.is_staff:
        existing_products = list(Product.objects.values_list("name", flat=True))
        category_data = Category.objects.all().order_by('name')
        if request.method == "POST":
            name = request.POST['name']
            description = request.POST.get('description','')
            image = request.FILES.get('image','')
            price = request.POST['price']
            price = Decimal(price)
            stock = request.POST['stock']
            category_id = request.POST['categoryId']
            category = Category.objects.get(id=category_id)
            size = request.POST['size']
            brand = request.POST.get('brand','')
            is_taxable = request.POST.get('taxable') == 'true'
            gst_percentage_raw = request.POST.get('gstPercentage', '')
            gst_percentage = (
                Decimal(gst_percentage_raw) if is_taxable and gst_percentage_raw else None
            )
            product=Product.objects.create(
                name=name,
                description=description,
                image=image,
                price=price,
                stock=stock,
                category = category,
                size=size,
                brand=brand,
                is_taxable=is_taxable,
                gst_percentage=gst_percentage,
            )
            subscribers = Subscription.objects.filter(is_active=True)
            recipient_list = [sub.email for sub in subscribers]
            if recipient_list:
                subject = f"New Product: {product.name}"
                message = render_to_string('NewProduct.html', {'product': product})
                send_mail(
                    subject,
                    '',
                    settings.DEFAULT_FROM_EMAIL,
                    recipient_list,
                    html_message=message
                )
            messages.success(request, 'Product added successfully.')
            return redirect('add_product')
        return render(request, 'AddProduct.html', {'existing_products': existing_products, 'category': category_data})
    else:
        return redirect('login_page')
    

def view_product(request):
    if request.user.is_authenticated and request.user.is_staff:
        product = Product.objects.all().order_by('-id')
        return render(request, 'ViewProduct.html', {'product': product})
    else:
        return redirect('login_page')
    

def delete_product(request, id):
    if request.user.is_authenticated and request.user.is_staff:
        product = Product.objects.filter(id=id).first()
        if product:
            if product.image and os.path.isfile(product.image.path):
                os.remove(product.image.path)
            product.delete()
        messages.success(request, 'Product deleted successfully.')
        return redirect('view_product')
    else:
        return redirect('login_page')
    

def edit_product(request, id):
    if request.user.is_authenticated and request.user.is_staff:
        product = Product.objects.filter(id=id).first()
        existing_products = list(Product.objects.values_list("name", flat=True).exclude(id=id))
        category_data = Category.objects.all().order_by('-name')
        if request.method == 'POST':
            name = request.POST['name']
            description = request.POST.get('description','')
            image = request.FILES.get('image','')
            price = request.POST['price']
            price = Decimal(price)
            stock = request.POST['stock']
            category_id = request.POST['categoryId']
            category = Category.objects.get(id=category_id)
            size = request.POST['size']
            brand = request.POST.get('brand','')
            product.name = name
            product.save()
            product.description = description
            product.save()
            if image:
                if product.image and os.path.isfile(product.image.path):
                    os.remove(product.image.path)
                product.image = image
                product.save()
            product.price = price
            product.save()
            product.stock = stock
            product.save()
            product.category = category
            product.save()
            product.size=size
            product.save()
            product.brand=brand
            product.save()
            is_taxable = request.POST.get('taxable') == 'true'
            gst_percentage_raw = request.POST.get('gstPercentage', '')
            gst_percentage = (
                Decimal(gst_percentage_raw) if is_taxable and gst_percentage_raw else None
            )
            product.is_taxable = is_taxable
            product.save()
            product.gst_percentage = gst_percentage
            product.save()
            messages.success(request, 'Product edited successfully.')
            return redirect('view_product')
        return render(request, 'EditProduct.html', {'product': product, 'existing_products': existing_products, 'category': category_data})
    else:
        return redirect('login_page')


def view_customer(request):
    if request.user.is_authenticated and request.user.is_staff:
        customer = Customer.objects.all().order_by('-id')
        return render(request, 'ViewCustomer.html', {'customer': customer})
    else:
        return redirect('login_page')
    

def delete_customer(request, id):
    if request.user.is_authenticated and request.user.is_staff:
        customer = Customer.objects.filter(id=id).first()
        userId = customer.user.id
        user = User.objects.filter(id=userId).first()
        if customer:
            if customer.photo and os.path.isfile(customer.photo.path):
                os.remove(customer.photo.path)
            customer.delete()
        user.delete()
        messages.success(request, 'Customer data deleted successfully.')
        return redirect('view_customer')
    else:
        return redirect('login_page')
    

def view_category_customer(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            category = Category.objects.all().order_by('name')
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            order_data = request.session.get('last_order')
            if order_data:
                del request.session['last_order']
            return render(request, 'ViewCategoryCustomer.html', {'category': category, 'cart_item_count': cart_item_count, 'order': order_data})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def view_product_customer(request, id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            category = Category.objects.get(id=id)
            product = Product.objects.filter(category=category).order_by('-id')
            cart_item_count = Cart.objects.filter(customer=customer).count()
            favorite_ids = Favorite.objects.filter(customer=customer).values_list('product__id', flat=True)
            return render(request, 'ViewProductCustomer.html', {'product': product, 'cart_item_count': cart_item_count, 'favorite_ids': favorite_ids})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def view_product_details_customer(request, id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            product = Product.objects.get(id=id)
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            reviews = product.review.select_related('customer') \
                .prefetch_related('review_image') \
                .order_by('-id')
            has_purchased = Purchase.objects.filter(product=product, customer=customer).exists()
            return render(request, 'ViewProductDetailsCustomer.html', {'product': product, 'customer': customer, 'cart_item_count': cart_item_count, 'reviews': reviews, 'has_purchased': has_purchased})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')


def buy_now_submission(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            customer_id = request.POST['buyNowCustomerId']
            customer = Customer.objects.get(id=customer_id)
            product_id = request.POST['buyNowProductId']
            product = Product.objects.get(id=product_id)
            quantity = int(request.POST['buyNowQuantity'])
            address = request.POST['buyNowAddress']
            alternative_number = request.POST.get('buyNowAlternativeNumber','')
            amount = request.POST['originalAmount']
            buy_now_amount = request.POST['buyNowAmount']
            payment_option = request.POST['paymentOption']
            coupon_id = request.POST.get('couponId','')
            coupon = None
            if coupon_id:
                coupon = Coupon.objects.get(id=coupon_id)
            eta = request.POST.get('buy_now_eta','ETA unavailable')
            Purchase.objects.create(
                customer=customer,
                product=product,
                quantity=quantity,
                address=address,
                alternative_number=alternative_number,
                amount=amount,
                payment_option=payment_option,
                coupon=coupon,
                eta = eta
            )
            product.stock = product.stock - quantity
            product.save()
            if coupon_id:
                CouponUsage.objects.create(customer=customer, coupon=coupon)
            gst = f"{product.gst_percentage}%" if product.gst_percentage else "Non-Taxable"
            subject = f"Order Confirmation - {product.name}"
            html_message = render_to_string('OrderConfirmation.html', {
                'customer': customer,
                'product': product,
                'quantity': quantity,
                'address': address,
                'alternative_number': alternative_number,
                'amount': buy_now_amount,
                'payment_option': payment_option,
                'gst': gst,
            })
            plain_message = strip_tags(html_message)
            from_email = 'jibinbiju308@gmail.com'
            to_email = [customer.user.email]
            send_mail(subject, plain_message, from_email, to_email, html_message=html_message)
            request.session['last_order'] = {
                'type': 'buy_now',
                'items': [{
                    'name': product.name,
                    'quantity': quantity,
                    'price': buy_now_amount,
                    'gst': gst,
                }],
                'payment_option': payment_option,
                'address': address,
                'alternative_number': alternative_number,
                'customer': customer.name
            }
            success_url = reverse('view_category_customer')
            today = timezone.now().date()
            one_month_ago = timezone.now() - timedelta(days=30)
            total_quantity = Purchase.objects.filter(
                customer=customer,
                created_at__gte=one_month_ago
            ).aggregate(total=Sum('quantity'))['total'] or 0
            if total_quantity >= 5:
                recently_assigned = CouponAssigned.objects.filter(
                    customer=customer,
                    coupon__valid_until__gte=today + timedelta(days=30)
                ).exists()
                if not recently_assigned:
                    valid_coupons = Coupon.objects.filter(
                        discount_percent=10,
                        valid_until__gte=today + timedelta(days=30)
                    )
                    for coupon in valid_coupons:
                        already_used = CouponUsage.objects.filter(customer=customer, coupon=coupon).exists()
                        already_assigned = CouponAssigned.objects.filter(customer=customer, coupon=coupon).exists()
                        if not already_used and not already_assigned:
                            CouponAssigned.objects.create(customer=customer, coupon=coupon)
                            break
            return HttpResponse(
                f"<script>alert('Payment is successful! Thank you for your purchase.');"
                f" window.location.href = '{success_url}';</script>"
            )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def add_to_cart(request, id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            product = Product.objects.get(id=id)
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item, created = Cart.objects.get_or_create(customer=customer, product=product)
            if not created:
                cart_item.quantity += 1
                cart_item.save()
            success_url = reverse('view_cart')
            return HttpResponse(
                f"<script>alert('Product added to cart.');"
                f" window.location.href = '{success_url}';</script>"
            )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def view_cart(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            cart = Cart.objects.filter(customer=customer)
            total = sum(item.total_price() for item in cart)
            order_data = request.session.get('last_order')
            if order_data:
                del request.session['last_order']
            return render(request, 'ViewCart.html', {'cart_item_count': cart_item_count, 'cart': cart, 'total': total, 'order': order_data, 'customer': customer})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def increase_cart_quantity(request, id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart = Cart.objects.get(product__id=id, customer=customer)
            cart.quantity += 1
            cart.save()
            return redirect('view_cart')
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def decrease_cart_quantity(request, id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart = Cart.objects.get(product__id=id, customer=customer)
            if cart.quantity < 2:
                cart.delete()
                success_url = reverse('view_cart')
                return HttpResponse(
                    f"<script>alert('Product deleted from cart.');"
                    f" window.location.href = '{success_url}';</script>"
                )
            else:
                cart.quantity -= 1
                cart.save()
            return redirect('view_cart')
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')

def delete_cart(request, id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart = Cart.objects.get(product__id=id, customer=customer)
            cart.delete()
            success_url = reverse('view_cart')
            return HttpResponse(
                f"<script>alert('Product deleted from cart.');"
                f" window.location.href = '{success_url}';</script>"
            )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')


def cart_submission(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            if request.method == 'POST':
                address = request.POST['address']
                alternative_number = request.POST.get('alternativeNumber','')
                payment_option = request.POST['paymentOption']
                user = User.objects.get(id=user_id)
                customer = Customer.objects.get(user=user)
                cart_items = Cart.objects.filter(customer=customer)
                coupon_id = request.POST.get('couponId', '')
                total_amount = request.POST.get('amount')
                cart_amount = request.POST.get('cartAmount')
                coupon = None
                if coupon_id:
                    coupon = Coupon.objects.get(id=coupon_id)
                eta = request.POST.get('eta','ETA unavailable')
                purchased_items = []
                for item in cart_items:
                    if item.quantity <= item.product.stock:
                        Purchase.objects.create(
                            customer=customer,
                            product=item.product,
                            quantity=item.quantity,
                            amount=item.total_price(),
                            alternative_number=alternative_number,
                            payment_option=payment_option,
                            address=address,
                            coupon=coupon,
                            eta=eta
                        )
                        purchased_items.append({
                            'name': item.product.name,
                            'quantity': item.quantity,
                            'price': item.total_price(),
                            'gst': f"{item.product.gst_percentage}%" if item.product.gst_percentage else "Non-Taxable"
                        })
                        item.product.stock -= item.quantity
                        item.product.save()
                    else:
                        success_url = reverse('view_cart')
                        return HttpResponse(
                            f"<script>alert('Product is out of stock.');"
                            f" window.location.href = '{success_url}';</script>"
                        )
                subject = "Your Order Confirmation - HygieCart"
                html_message = render_to_string('CartOrderConfirmation.html', {
                    'customer': customer,
                    'items': purchased_items,
                    'address': address,
                    'alternative_number': alternative_number,
                    'payment_option': payment_option,
                    'amount': cart_amount,
                })
                plain_message = strip_tags(html_message)
                from_email = 'jibinbiju308@gmail.com'
                to_email = [customer.user.email]
                send_mail(subject, plain_message, from_email, to_email, html_message=html_message)
                request.session['last_order'] = {
                    'type': 'cart',
                    'items': [
                        {
                            'name': item.product.name,
                            'quantity': item.quantity,
                            'price': str(item.total_price()),
                            'gst': f"{item.product.gst_percentage}%" if item.product.gst_percentage else "Non-Taxable"
                        }
                        for item in cart_items
                    ],
                    'payment_option': payment_option,
                    'address': address,
                    'alternative_number': alternative_number,
                    'total_amount': str(cart_amount),
                    'customer':customer.name
                }
                if coupon_id:
                    CouponUsage.objects.create(customer=customer, coupon=coupon)
                cart_items.delete()
                success_url = reverse('view_cart')

                today = timezone.now().date()
                one_month_ago = timezone.now() - timedelta(days=30)
                total_quantity = Purchase.objects.filter(
                    customer=customer,
                    created_at__gte=one_month_ago
                ).aggregate(total=Sum('quantity'))['total'] or 0
                if total_quantity >= 5:
                    recently_assigned = CouponAssigned.objects.filter(
                        customer=customer,
                        coupon__valid_until__gte=today + timedelta(days=30)
                    ).exists()
                    if not recently_assigned:
                        valid_coupons = Coupon.objects.filter(
                            discount_percent=10,
                            valid_until__gte=today + timedelta(days=30)
                        )
                        for coupon in valid_coupons:
                            already_used = CouponUsage.objects.filter(customer=customer, coupon=coupon).exists()
                            already_assigned = CouponAssigned.objects.filter(customer=customer, coupon=coupon).exists()
                            if not already_used and not already_assigned:
                                CouponAssigned.objects.create(customer=customer, coupon=coupon)
                                break

                return HttpResponse(
                    f"<script>alert('Payment is successful! Thank you for your purchase.');"
                    f" window.location.href = '{success_url}';</script>"
                )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

@csrf_exempt
def toggle_favorite_ajax(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            if request.method == 'POST':
                product_id = request.POST.get('product_id')
                product = Product.objects.get(id=product_id)
                user = User.objects.get(id=user_id)
                customer = Customer.objects.get(user=user)
                favorite, created = Favorite.objects.get_or_create(customer=customer, product=product)
                if not created:
                    favorite.delete()
                    return JsonResponse({'status': 'removed'})
                else:
                    return JsonResponse({'status': 'added'})
            return JsonResponse({'status': 'error'}, status=400)
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def customer_favorites(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            favorites = Favorite.objects.filter(customer=customer).select_related('product')
            products = [fav.product for fav in favorites]
            cart_item_count = Cart.objects.filter(customer=customer).count()
            return render(request, 'Favorites.html', {'products': products, 'cart_item_count': cart_item_count})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')


def toggle_favorite(request, product_id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            product = Product.objects.get(id=product_id)
            favorite, created = Favorite.objects.get_or_create(customer=customer, product=product)
            if not created:
                favorite.delete()
                return JsonResponse({'status': 'removed'})
            return JsonResponse({'status': 'added'})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def submit_review(request, product_id):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            if request.method == 'POST':
                user_id = request.session.get('user_id', '')
                user = User.objects.get(id=user_id)
                customer = Customer.objects.get(user=user)
                product = get_object_or_404(Product, id=product_id)
                has_purchased = Purchase.objects.filter(product=product, customer=customer).exists()
                success_url = reverse('view_product_details_customer', kwargs={'id': product_id})
                if has_purchased:
                    rating = request.POST.get('rating')
                    comment = request.POST.get('comment','')
                    review = Review.objects.create(product=product, customer=customer, rating=rating, comment=comment)
                    for img in request.FILES.getlist('images',''):
                        ReviewImage.objects.create(review=review, image=img)
                    return HttpResponse(
                        f"<script>alert('Review submitted successfully!');"
                        f"window.location.href = '{success_url}';</script>"
                    )
                else:
                    return HttpResponse(
                        f"<script>alert('You are not allowed to submit a review for this product.');"
                        f"window.location.href = '{success_url}';</script>"
                    )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def product_filter_page(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            products = Product.objects.all().order_by('-id')
            user_id = request.session.get('user_id', '')
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            favorite_ids = Favorite.objects.filter(customer=customer).values_list('product__id', flat=True)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            return render(request, 'ProductFilter.html', {'products': products, 'favorite_ids': favorite_ids, 'cart_item_count': cart_item_count})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def filter_products_ajax(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            size = request.GET.get('size', '')
            brand = request.GET.get('brand', '')
            min_price = request.GET.get('min_price')
            max_price = request.GET.get('max_price')
            search = request.GET.get('search', '')
            products = Product.objects.all().order_by('-id')
            if size:
                products = products.filter(size__iexact=size)
            if brand:
                products = products.filter(brand__icontains=brand)
            if min_price:
                products = products.filter(price__gte=min_price)
            if max_price:
                products = products.filter(price__lte=max_price)
            if search:
                products = products.filter(name__icontains=search)
            if search:
                try:
                    user = User.objects.get(id=user_id)
                    customer = Customer.objects.get(user=user)
                    for product in products:
                        history, created = SearchHistory.objects.get_or_create(
                            customer=customer,
                            product=product,
                            defaults={'searched_at': timezone.now(), 'search_count': 1}
                        )
                        if not created:
                            history.search_count += 1
                            history.searched_at = timezone.now()
                            history.save()
                except (User.DoesNotExist, Customer.DoesNotExist):
                    pass
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            favorite_ids = Favorite.objects.filter(customer=customer).values_list('product__id', flat=True)
            html = render_to_string('ProductCards.html', {'products': products, 'favorite_ids': favorite_ids})
            return HttpResponse(html)
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def generate_coupon_code(length=8):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))


def add_coupon(request):
    if request.user.is_authenticated and request.user.is_staff:
        if request.method == 'POST':
            name = request.POST.get('name')
            valid_until = request.POST.get('validUntil')
            discount_percentage = request.POST.get('discountPercent')
            while True:
                code = generate_coupon_code()
                if not Coupon.objects.filter(code=code).exists():
                    break
            coupon = Coupon.objects.create(
                name=name,
                code=code,
                valid_until=valid_until,
                discount_percent=discount_percentage
            )
            messages.success(request, f"Coupon '{coupon.name}' added with code {coupon.code}.")
            print(name,valid_until,discount_percentage, code)
            return redirect('add_coupon')
        else:
            return render(request, 'AddCoupon.html')
    else:
        return redirect('login_page')
    

def view_coupon(request):
    if request.user.is_authenticated and request.user.is_staff:
        coupon = Coupon.objects.all().order_by('-id')
        today = date.today()
        return render(request, 'ViewCoupon.html', {'coupon': coupon, 'today': today})
    else:
        return redirect('login_page')
    

@csrf_exempt
def validate_coupon(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            if request.method == 'POST':
                data = json.loads(request.body)
                code = data.get('code')
                customer_id = data.get('customer_id')
                product_id = data.get('product_id')
                try:
                    coupon = Coupon.objects.get(code__iexact=code)
                except Coupon.DoesNotExist:
                    return JsonResponse({'status': 'invalid'})
                if not coupon.is_valid():
                    return JsonResponse({'status': 'expired'})
                customer = Customer.objects.get(id=customer_id)
                product = Product.objects.get(id=product_id)
                if Purchase.objects.filter(customer=customer, coupon=coupon).exists():
                    return JsonResponse({'status': 'used'})
                return JsonResponse({
                    'status': 'valid',
                    'discount_percent': coupon.discount_percent,
                    'coupon_id': coupon.id
                })
            return JsonResponse({'status': 'error'})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')


@csrf_exempt
def validate_coupon_cart(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            if request.method == 'POST':
                user = User.objects.get(id=user_id)
                customer = Customer.objects.get(user=user)
                data = json.loads(request.body)
                code = data.get('code')
                try:
                    coupon = Coupon.objects.get(code__iexact=code)
                except Coupon.DoesNotExist:
                    return JsonResponse({'status': 'invalid'})
                if not coupon.is_valid():
                    return JsonResponse({'status': 'expired'})
                if CouponUsage.objects.filter(customer=customer, coupon=coupon).exists():
                    return JsonResponse({'status': 'used'})
                return JsonResponse({
                    'status': 'valid',
                    'discount_percent': coupon.discount_percent,
                    'coupon_id': coupon.id
                })
            return JsonResponse({'status': 'error'})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')


def resetPassword(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            if request.method == 'POST':
                password = request.POST['password']
                newPassword = request.POST['newPassword']
                confirmPassword = request.POST['confirmPassword']
                user = User.objects.get(id=user_id)
                if not user.check_password(password):
                    messages.warning(request, 'The current password you entered is incorrect. Please try again.')
                    return redirect('resetPassword')
                if newPassword != confirmPassword:
                    messages.warning(request, 'New password and confirm password do not match. Please try again.')
                    return redirect('resetPassword')
                if len(newPassword) < 6 or not any(char.isupper() for char in newPassword) \
                        or not any(char.isdigit() for char in newPassword) \
                        or not any(char in '!@#$%^&*()_+-=[]{}|;:,.<>?/~' for char in newPassword):
                    messages.warning(request, 'Password must be at least 6 characters long, contain at least one uppercase letter, one digit, and one special character.')
                    return redirect('resetPassword')
                user.set_password(newPassword)
                user.save()
                messages.success(request, 'Your password has been changed successfully! Please log in again.')
                return redirect('resetPassword')
            return render(request, 'ResetPassword.html', {'cart_item_count': cart_item_count})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def view_orders(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            purchase = Purchase.objects.filter(customer=customer).order_by('-id')
            cart_item_count = Cart.objects.filter(customer=customer).count()
            today = timezone.now().date()
            seven_days_ago = timezone.now() - timedelta(days=7)
            return render(request, 'ViewOrders.html', {'purchase': purchase, 'cart_item_count': cart_item_count, 'seven_days_ago': seven_days_ago})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')  


def view_coupons_customer(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            coupon_assigned = CouponAssigned.objects.filter(customer=customer).order_by('-id')
            cart_item_count = Cart.objects.filter(customer=customer).count()
            return render(request, 'ViewCouponsCustomer.html', {'coupon_assigned': coupon_assigned, 'cart_item_count': cart_item_count})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')  


def view_delivery_address(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            return render(request, 'ViewDeliveryAddress.html', {'cart_item_count': cart_item_count, 'customer': customer})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def update_delivery_address(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            address = request.POST['address']
            customer.address = address
            customer.save()
            success_url = reverse('view_delivery_address')
            return HttpResponse(
                f"<script>alert('Delivery address updated successfully.');"
                f"window.location.href = '{success_url}';</script>"
            )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def update_delivery_address2(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            address2 = request.POST['address2']
            customer.address2 = address2
            customer.save()
            success_url = reverse('view_delivery_address')
            return HttpResponse(
                f"<script>alert('Delivery address updated successfully.');"
                f"window.location.href = '{success_url}';</script>"
            )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def update_delivery_address3(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            address3 = request.POST['address3']
            customer.address3 = address3
            customer.save()
            success_url = reverse('view_delivery_address')
            return HttpResponse(
                f"<script>alert('Delivery address updated successfully.');"
                f"window.location.href = '{success_url}';</script>"
            )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def discount_add(request):
    if request.user.is_authenticated and request.user.is_staff:
        products = Product.objects.all().order_by('name')
        if request.method == "POST":
            product_id = request.POST['productId']
            product = Product.objects.get(id=product_id)
            discount_percentage = request.POST['discountPercentage']
            discount_percentage = Decimal(discount_percentage)
            product.discount_percentage = discount_percentage
            product.save()
            purchasers = Purchase.objects.filter(product=product).values_list('customer', flat=True).distinct()
            subscribed_customers = Subscription.objects.filter(
                customer_id__in=purchasers,
                is_active=True
            )
            for sub in subscribed_customers:
                subject = "A product you purchased is now on offer!"
                to_email = sub.email
                context = {
                    'product': product,
                    'customer': sub.customer,
                }
                message = render_to_string('DiscountEmail.html', context)
                send_mail(
                    subject,
                    '',
                    settings.DEFAULT_FROM_EMAIL,
                    [to_email],
                    html_message=message
                )
            messages.success(request, 'Offer added successfully.')
            return redirect('discount_add')
        return render(request, 'DiscountAdd.html', {'products': products})
    else:
        return redirect('login_page')
    

def return_policy(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            if request.method == 'POST':
                purchase_id = request.POST['purchaseId']
                purchase = Purchase.objects.get(id=purchase_id)
                reason = request.POST['reason']
                notes = request.POST['notes']
                image = request.FILES.getlist('image')
                quantity = request.POST['quantity']
                return_request = ReturnRequest.objects.create(
                    purchase = purchase,
                    reason = reason,
                    notes = notes,
                    quantity = quantity
                )
                for i in image:
                    ReturnRequestImage.objects.create(
                       return_request=return_request,
                       image=i 
                    )
                success_url = reverse('view_orders')
                return HttpResponse(
                    f"<script>alert('Return request is submitted.');"
                    f"window.location.href = '{success_url}';</script>"
                )
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def view_return(request):
    if request.user.is_authenticated and request.user.is_staff:
        return_request = ReturnRequest.objects.all().order_by('-requested_on')
        if request.method == 'POST':
            return_request_id = request.POST['returnRequestId'] 
            return_request = ReturnRequest.objects.get(id=return_request_id)
            email = return_request.purchase.customer.user.email
            return_request.status = 'Confirmed'
            return_request.save()
            return_request.processed_on = datetime.now()
            return_request.save()
            purchase = return_request.purchase
            purchase.is_returned=1
            purchase.save()
            product_name = return_request.purchase.product.name
            subject = f"Return Approved - Replacement for {product_name}"
            message = f"""
                Dear {return_request.purchase.customer.name},

                We have reviewed the images and notes provided for your return request of the product "{product_name}". 
                After verifying the evidence, we have determined that the product is indeed defective or damaged.

                A replacement will be sent to you shortly. You will receive a notification once it's dispatched.

                Thank you for your patience.

                Best regards,  
                HygieCart Team
                """
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [email],
                fail_silently=False
            )
            messages.success(request, "Return approved and email sent to customer.")
            return redirect('view_return')
        return render(request, 'ViewReturn.html', {'return_request': return_request})
    else:
        return redirect('login_page')
    

def return_request_detail(request, pk):
    if request.user.is_authenticated and request.user.is_staff:
        try:
            return_request = ReturnRequest.objects.get(id=pk)
            images = return_request.images.all()
            image_urls = [img.image.url for img in images]

            data = {
                'product_name': return_request.purchase.product.name,
                'reason': return_request.reason,
                'quantity': return_request.quantity,
                'notes': return_request.notes,
                'images': image_urls,
                'status': return_request.status,
                'requested_on': return_request.requested_on,
            }
            return JsonResponse(data)
        except ReturnRequest.DoesNotExist:
            return JsonResponse({'error': 'Return request not found'}, status=404)
    else:
        return redirect('login_page')


def dashboard_dealer(request):
    if request.user.is_authenticated:
        dealer_id = request.session.get('dealer_id')
        if dealer_id:
            user = User.objects.get(id=dealer_id)
            dealer = Dealer.objects.get(user=user)
            return render(request, 'DashboardDealer.html', {'dealer': dealer})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')


def dealer_view(request):
    if request.user.is_authenticated and request.user.is_staff:
        dealer = Dealer.objects.all().order_by('-id')
        return render(request, 'DealerView.html', {'dealer': dealer})
    else:
        return redirect('login_page')


def dealer_approval(request, id):
    if request.user.is_authenticated and request.user.is_staff:
        dealer = Dealer.objects.get(id=id)
        dealer.approved=1
        dealer.save()
        user = dealer.user
        password = str(random.randint(100000, 999999))
        user.set_password(password)
        user.save()
        send_mail(
            'Request approved!',
            f'Username : {user.username}\nPassword : {password}\nEmail : {user.email}',
                settings.EMAIL_HOST_USER,
                {user.email}
            )
        messages.success(request, "Dealer request is approved.")
        return redirect('dealer_view')
    else:
        return redirect('login_page')
    

def customer_chat_view(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            admin_user = User.objects.filter(is_staff=True).first()
            user = User.objects.get(id=user_id)
            customer = Customer.objects.get(user=user)
            cart_item_count = Cart.objects.filter(customer=customer).count()
            if request.method == "POST":
                msg = request.POST.get("message")
                ChatMessage.objects.create(sender=user, receiver=admin_user, message=msg)
                return redirect('customer_chat_view')
            messages = ChatMessage.objects.filter(
                (Q(sender=user) & Q(receiver=admin_user)) |
                (Q(sender=admin_user) & Q(receiver=user))
            ).order_by("timestamp")
            return render(request, "CustomerChat.html", {"messages": messages, 'cart_item_count': cart_item_count})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def admin_chat_view(request, customer_id=None):
    if request.user.is_authenticated and request.user.is_staff:
        customer_ids = ChatMessage.objects.filter(
            Q(sender__customer__isnull=False) | Q(receiver__customer__isnull=False)
        ).values_list('sender', flat=True).union(
            ChatMessage.objects.filter(
                Q(sender__customer__isnull=False) | Q(receiver__customer__isnull=False)
            ).values_list('receiver', flat=True)
        ).order_by('-timestamp')
        customers = User.objects.filter(id__in=customer_ids, customer__isnull=False).distinct()
        selected_customer = User.objects.get(id=customer_id) if customer_id else None
        messages = []
        if selected_customer:
            messages = ChatMessage.objects.filter(
                (Q(sender=request.user) & Q(receiver=selected_customer)) |
                (Q(sender=selected_customer) & Q(receiver=request.user))
            ).order_by("-timestamp")
        if request.method == "POST" and selected_customer:
            message_content = request.POST.get('message') 
            if message_content:
                ChatMessage.objects.create(
                    sender=request.user,
                    receiver=selected_customer,
                    message=message_content
                )
                return redirect('admin_chat_with_customer', customer_id=selected_customer.id)
        return render(request, "AdminChat.html", {
            "customers": customers,
            "messages": messages,
            "selected_customer": selected_customer
        })
    return redirect('login_page')


def get_estimated_delivery(request):
    if request.user.is_authenticated:
        user_id = request.session.get('user_id', '')
        if user_id:
            if request.method == "POST":
                address = request.POST.get('address')
                if not address:
                    return JsonResponse({'error': 'No address provided'}, status=400)
                try:
                    company_address = "Ernakulam, Kerala"
                    geolocator = Nominatim(user_agent="hygie_cart_portal")
                    company_location = geolocator.geocode(company_address)
                    user_location = geolocator.geocode(address)
                    if not company_location or not user_location:
                        return JsonResponse({'error': 'Unable to geocode address'}, status=400)
                    company_coords = (company_location.latitude, company_location.longitude)
                    user_coords = (user_location.latitude, user_location.longitude)
                    distance_km = geodesic(company_coords, user_coords).km
                    delivery_days = max(1, round(distance_km / 50))
                    eta = date.today() + timedelta(days=delivery_days)
                    return JsonResponse({'eta': eta.strftime('%d %b %Y')})
                except Exception as e:
                    return JsonResponse({'error': str(e)}, status=500)
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    
def orders_admin(request):
    if request.user.is_authenticated and request.user.is_staff:
        purchase = Purchase.objects.exclude(
            return_request__status='Confirmed'
        ).order_by('-id')
        return render(request, 'orders_admin.html', {'purchase': purchase})
    else:
        return redirect('login_page')
    

def hub(request):
    if request.user.is_authenticated and request.user.is_staff:
        customer_phones = list(Customer.objects.values_list("phone", flat=True))
        dealer_phones = list(Dealer.objects.values_list("phone", flat=True))
        hub_phones = list(Hub.objects.values_list("phone", flat=True))
        branch_phones = list(Branch.objects.values_list("phone", flat=True))
        delivery_agent_phones = list(DeliveryAgent.objects.values_list("phone", flat=True))
        existing_phones = customer_phones + dealer_phones + hub_phones + branch_phones + delivery_agent_phones
        existing_usernames = list(User.objects.values_list("username", flat=True))
        existing_emails = list(User.objects.values_list("email", flat=True))
        existing_names = list(Hub.objects.values_list("name", flat=True))
        if request.method == 'POST':
            name = request.POST['name'].strip()
            username = request.POST['username'].strip()
            phone = request.POST['phone'].strip()
            email = request.POST['email'].strip()
            address = request.POST['address'].strip()
            state = request.POST['state'].strip()
            area = request.POST['area'].strip()
            pincode = request.POST['pincode'].strip()
            district = request.POST['district'].strip()
            errors = []
            if not name:
                errors.append("Name is required.")
            elif name in existing_names:
                errors.append("Hub with this name already exists.")
            if not username:
                errors.append("Username is required.")
            elif username in existing_usernames:
                errors.append("Username already taken.")
            if not re.fullmatch(r"^[0-9]{10}$", phone):
                errors.append("Phone number must be 10 digits.")
            elif phone in existing_phones:
                errors.append("Phone number already exists.")
            if not re.fullmatch(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
                errors.append("Enter a valid email address.")
            elif email in existing_emails:
                errors.append("Email already exists.")
            if not address:
                errors.append("Address is required.")
            if not state:
                errors.append("State is required.")
            if not area:
                errors.append("City is required.")
            if not re.fullmatch(r"^[0-9]{6}$", pincode):
                errors.append("Pincode must be exactly 6 digits.")
            if not district:
                errors.append("District is required.")
            if errors:
                for error in errors:
                    messages.error(request, error)
                return render(request, 'hub.html', {
                    'existing_names': existing_names,
                    'existing_phones': existing_phones,
                    'existing_usernames': existing_usernames,
                    'existing_emails': existing_emails,
                })
            user = User.objects.create(
                username=username,
                email=email
            )
            password = str(random.randint(100000, 999999))
            user.set_password(password)
            user.save()
            Hub.objects.create(
                name=name,
                phone=phone,
                address=address,
                state=state,
                area=area,
                pincode=pincode,
                user=user,
                district=district
            )
            message = f"""
                <p><b>Username:</b> {user.username}</p>
                <p><b>Password:</b> {password}</p>
                <p><b>Email:</b> {user.email}</p>
            """
            email = EmailMessage(
                subject='Hub registration successful',
                body=message,
                from_email=settings.EMAIL_HOST_USER,
                to=[user.email],
            )
            email.content_subtype = "html"
            email.send()
            messages.success(request,'Hub registered successfully.')
            return redirect('hub')
        return render(request, 'hub.html',{'existing_names':existing_names,'existing_phones':existing_phones,'existing_usernames':existing_usernames,'existing_emails':existing_emails})
    else:
        return redirect('login_page')
    

def dashboard_hub(request):
    if request.user.is_authenticated:
        hub_id = request.session.get('hub_id')
        if hub_id:
            return render(request, 'dashboard_hub.html')
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def branch(request):
    if request.user.is_authenticated and request.user.is_staff:
        hubs = Hub.objects.all().order_by('name')
        customer_phones = list(Customer.objects.values_list("phone", flat=True))
        dealer_phones = list(Dealer.objects.values_list("phone", flat=True))
        hub_phones = list(Hub.objects.values_list("phone", flat=True))
        branch_phones = list(Branch.objects.values_list("phone", flat=True))
        delivery_agent_phones = list(DeliveryAgent.objects.values_list("phone", flat=True))
        existing_phones = customer_phones + dealer_phones + hub_phones + branch_phones + delivery_agent_phones
        existing_usernames = list(User.objects.values_list("username", flat=True))
        existing_emails = list(User.objects.values_list("email", flat=True))
        existing_names = list(Branch.objects.values_list("name", flat=True))
        if request.method == 'POST':
            name = request.POST['name'].strip()
            username = request.POST['username'].strip()
            phone = request.POST['phone'].strip()
            email = request.POST['email'].strip()
            address = request.POST['address'].strip()
            state = request.POST['state'].strip()
            area = request.POST['area'].strip()
            pincode = request.POST['pincode'].strip()
            district = request.POST['district'].strip()
            hub_id = request.POST['hub_id'].strip()
            hub = Hub.objects.get(id=hub_id)
            errors = []
            if not name:
                errors.append("Brach name is required.")
            elif name in existing_names:
                errors.append("Branch with this name already exists.")
            if not username:
                errors.append("Username is required.")
            elif username in existing_usernames:
                errors.append("Username already taken.")
            if not re.fullmatch(r"^[0-9]{10}$", phone):
                errors.append("Phone number must be 10 digits.")
            elif phone in existing_phones:
                errors.append("Phone number already exists.")
            if not re.fullmatch(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
                errors.append("Enter a valid email address.")
            elif email in existing_emails:
                errors.append("Email already exists.")
            if not address:
                errors.append("Address is required.")
            if not state:
                errors.append("State is required.")
            if not area:
                errors.append("City is required.")
            if not re.fullmatch(r"^[0-9]{6}$", pincode):
                errors.append("Pincode must be exactly 6 digits.")
            if not district:
                errors.append("District is required.")
            if not hub:
                errors.append("Hub is required.")
            if errors:
                for error in errors:
                    messages.error(request, error)
                return render(request, 'branch.html', {
                    'hubs':hubs,
                    'existing_names': existing_names,
                    'existing_phones': existing_phones,
                    'existing_usernames': existing_usernames,
                    'existing_emails': existing_emails,
                })
            user = User.objects.create(
                username=username,
                email=email
            )
            password = str(random.randint(100000, 999999))
            user.set_password(password)
            user.save()
            Branch.objects.create(
                name=name,
                phone=phone,
                address=address,
                state=state,
                area=area,
                pincode=pincode,
                user=user,
                district=district,
                hub=hub
            )
            message = f"""
                <p><b>Username:</b> {user.username}</p>
                <p><b>Password:</b> {password}</p>
                <p><b>Email:</b> {user.email}</p>
            """
            email = EmailMessage(
                subject='Branch registration successful',
                body=message,
                from_email=settings.EMAIL_HOST_USER,
                to=[user.email],
            )
            email.content_subtype = "html"
            email.send()
            messages.success(request,'Branch registered successfully.')
            return redirect('branch')
        return render(request, 'branch.html',{'hubs':hubs,'existing_names':existing_names,'existing_phones':existing_phones,'existing_usernames':existing_usernames,'existing_emails':existing_emails})
    else:
        return redirect('login_page')


def dashboard_branch(request):
    if request.user.is_authenticated:
        branch_id = request.session.get('branch_id')
        if branch_id:
            return render(request, 'dashboard_branch.html')
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def orders_hub(request):
    if request.user.is_authenticated:
        hub_id = request.session.get('hub_id')
        if hub_id:
            purchase = Purchase.objects.exclude(
                return_request__status='Confirmed'
            ).order_by('-id')
            user = User.objects.get(id=hub_id)
            hub = Hub.objects.get(user=user)
            branches = Branch.objects.filter(hub=hub)
            if request.method == 'POST':
                purchase_id = request.POST['purchase_id']
                purchase_obj=Purchase.objects.get(id=purchase_id)
                branch_id = request.POST['branch_id']
                branch=Branch.objects.get(id=branch_id)
                DispatchTracker.objects.create(
                    purchase=purchase_obj,
                    hub=hub,
                    branch=branch,
                    status='In Transit to Branch'
                )
                messages.success(request, 'Assigned successfully.')
                return redirect('orders_hub')
            return render(request, 'orders_hub.html',{'purchase':purchase,'branches': branches})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def delivery_agent(request):
    if request.user.is_authenticated:
        hub_id = request.session.get('hub_id')
        if hub_id:
            customer_phones = list(Customer.objects.values_list("phone", flat=True))
            dealer_phones = list(Dealer.objects.values_list("phone", flat=True))
            hub_phones = list(Hub.objects.values_list("phone", flat=True))
            branch_phones = list(Branch.objects.values_list("phone", flat=True))
            delivery_agent_phones = list(DeliveryAgent.objects.values_list("phone", flat=True))
            existing_phones = customer_phones + dealer_phones + hub_phones + branch_phones + delivery_agent_phones
            existing_usernames = list(User.objects.values_list("username", flat=True))
            existing_emails = list(User.objects.values_list("email", flat=True))
            if request.method == 'POST':
                name=request.POST['name'].strip()
                username=request.POST['username'].strip()
                phone=request.POST['phone'].strip()
                email=request.POST['email'].strip()
                address=request.POST['address'].strip()
                vehicle_number=request.POST['vehicle_number'].strip().upper()
                license=request.FILES['license']
                if not name or not username or not phone or not email or not address or not vehicle_number or not license:
                    messages.error(request, "All fields are required.")
                    return redirect('delivery_agent')
                if len(phone) != 10 or not phone.isdigit():
                    messages.error(request, "Phone number must be 10 digits.")
                    return redirect('delivery_agent')
                try:
                    validate_email(email)
                except ValidationError:
                    messages.error(request, "Invalid email address.")
                    return redirect('delivery_agent')
                if User.objects.filter(username=username).exists():
                    messages.error(request, "Username already exists.")
                    return redirect('delivery_agent')
                if User.objects.filter(email=email).exists():
                    messages.error(request, "Email already in use.")
                    return redirect('delivery_agent')
                if phone in existing_phones:
                    messages.error(request, "Phone number already registered.")
                    return redirect('delivery_agent')
                if not re.match(r'^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{4}$', vehicle_number):
                    messages.error(request, "Invalid vehicle number format.")
                    return redirect('delivery_agent')
                user = User.objects.create(
                    username=username,
                    email=email
                )
                password = str(random.randint(100000, 999999))
                user.set_password(password)
                user.save()
                DeliveryAgent.objects.create(
                    name=name,
                    phone=phone,
                    address=address,
                    vehicle_number=vehicle_number,
                    license=license,
                    user=user
                )
                message = f"""
                    <p><b>Username:</b> {user.username}</p>
                    <p><b>Password:</b> {password}</p>
                    <p><b>Email:</b> {user.email}</p>
                """
                email = EmailMessage(
                    subject='Delivery agent registration successful',
                    body=message,
                    from_email=settings.EMAIL_HOST_USER,
                    to=[user.email],
                )
                email.content_subtype = "html"
                email.send()
                messages.success(request,'Delivery agent registration succesful and login credentials have been sent to the provided email.')
                return redirect('delivery_agent')
            return render(request, 'delivery_agent.html',{'existing_usernames': existing_usernames, 'existing_emails': existing_emails, 'existing_phones': existing_phones})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def dashboard_delivery_agent(request):
    if request.user.is_authenticated:
        delivery_agent_id = request.session.get('delivery_agent_id')
        if delivery_agent_id:
            return render(request, 'dashboard_delivery_agent.html')
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def orders_branch(request):
    if request.user.is_authenticated:
        branch_id = request.session.get('branch_id')
        if branch_id:
            user = User.objects.get(id=branch_id)
            branch = Branch.objects.get(user=user)
            dispatch_tracker = DispatchTracker.objects.filter(branch=branch).exclude(
                purchase__return_request__status='Confirmed'
            ).order_by('-id')
            delivery_agent = DeliveryAgent.objects.all()
            if request.method == 'POST':
                dispatch_tracker_id = request.POST['dispatch_tracker_id']
                dispatch_tracker_obj=DispatchTracker.objects.get(id=dispatch_tracker_id)
                delivery_agent_id = request.POST['delivery_agent_id']
                delivery_agent_obj=DeliveryAgent.objects.get(id=delivery_agent_id)
                dispatch_tracker_obj.delivery_agent=delivery_agent_obj
                dispatch_tracker_obj.save()
                dispatch_tracker_obj.status='Arrived at Branch'
                dispatch_tracker_obj.save()
                messages.success(request, 'Assigned successfully.')
                return redirect('orders_branch')
            return render(request, 'orders_branch.html',{'dispatch_tracker':dispatch_tracker,'delivery_agent': delivery_agent})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')
    

def orders_delivery_agent(request):
    if request.user.is_authenticated:
        delivery_agent_id = request.session.get('delivery_agent_id')
        if delivery_agent_id:
            user = User.objects.get(id=delivery_agent_id)
            delivery_agent = DeliveryAgent.objects.get(user=user)
            dispatch_tracker = DispatchTracker.objects.filter(delivery_agent=delivery_agent).exclude(
                purchase__return_request__status='Confirmed'
            ).order_by('-id')
            if request.method == 'POST':
                dispatch_tracker_id = request.POST['dispatch_tracker_id']
                dispatch_tracker_obj=DispatchTracker.objects.get(id=dispatch_tracker_id)
                status = request.POST['status']
                eta = request.POST.get('eta','')
                formatted_eta = datetime.strptime(eta, '%Y-%m-%d').strftime('%d %b %Y') if eta else ''
                purchase = dispatch_tracker_obj.purchase
                if formatted_eta:
                    purchase.eta = formatted_eta
                    purchase.save()
                dispatch_tracker_obj.status=status
                dispatch_tracker_obj.save()
                if status == 'Delivered':
                    dispatch_tracker_obj.actual_delivery_datetime=localtime()
                    dispatch_tracker_obj.save()
                messages.success(request, 'Status updated.')
                return redirect('orders_delivery_agent')
            return render(request, 'orders_delivery_agent.html',{'dispatch_tracker':dispatch_tracker})
        else:
            return redirect('login_page')
    else:
        return redirect('login_page')