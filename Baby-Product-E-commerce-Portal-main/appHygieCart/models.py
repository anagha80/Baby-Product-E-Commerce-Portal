from django.utils import timezone
from django.db import models
from django.contrib.auth.models import User
from decimal import Decimal

# Create your models here.
class Customer(models.Model):
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, unique=True)
    address = models.TextField()
    address2 = models.TextField(null=True)
    address3 = models.TextField(null=True)
    age = models.IntegerField()
    photo = models.FileField(upload_to='photo/', null=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='customer')

class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='category_images/', blank=True, null=True)


class Product(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='product_images/')
    stock = models.IntegerField()
    brand = models.CharField(max_length=100, null=True, blank=True)
    size = models.CharField(max_length=100)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='product')
    is_taxable = models.BooleanField(default=False)
    gst_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    final_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    def save(self, *args, **kwargs):
        base_amount = self.price
        if self.is_taxable and self.gst_percentage:
            gst_amount = (self.price * self.gst_percentage) / Decimal(100)
            base_amount += gst_amount
        if self.discount_percentage:
            discount_amount = (base_amount * self.discount_percentage) / Decimal(100)
            self.final_amount = base_amount - discount_amount
        else:
            self.final_amount = base_amount
        super().save(*args, **kwargs)

class Coupon(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=50, unique=True)
    discount_percent = models.PositiveIntegerField()
    valid_until = models.DateField()
    
    def is_valid(self):
        return timezone.now().date() <= self.valid_until

    def __str__(self):
        return f"{self.name} ({self.code})"

class Purchase(models.Model):
    quantity = models.PositiveIntegerField()
    address = models.TextField()
    alternative_number = models.CharField(max_length=15, blank=True, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_option = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='customer')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='product')
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, related_name='coupon', null=True)
    eta = models.CharField(max_length=255, default='ETA unavailable')


class Cart(models.Model):
    quantity = models.PositiveIntegerField(default=1)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    def total_price(self):
        return self.quantity * self.product.final_amount
    
class Favorite(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='review')
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='review')
    rating = models.PositiveIntegerField()
    comment = models.TextField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

class ReviewImage(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name='review_image')
    image = models.ImageField(upload_to='review_images/', null=True)

class SearchHistory(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    searched_at = models.DateTimeField(default=timezone.now)
    search_count = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ('customer', 'product')

class CouponUsage(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE)
    used_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('customer', 'coupon')

class CouponAssigned(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE)
    assigned_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('customer', 'coupon')

class Subscription(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    email = models.EmailField()
    is_active = models.BooleanField(default=True)
    subscribed_on = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.customer.name} - {self.email}"
    

class ReturnRequest(models.Model):
    purchase = models.OneToOneField(Purchase, on_delete=models.CASCADE, related_name='return_request')
    reason = models.CharField(max_length=20, choices=[('Defective', 'Defective'), ('Damaged', 'Damaged')])
    status = models.CharField(max_length=20, default='Pending')
    requested_on = models.DateTimeField(auto_now_add=True)
    processed_on = models.DateTimeField(null=True, blank=True)
    notes = models.TextField()
    quantity = models.PositiveIntegerField()

class ReturnRequestImage(models.Model):
    return_request = models.ForeignKey(ReturnRequest, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='return_images/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

class Role(models.Model):
    role_name = models.CharField(max_length=10)

class Dealer(models.Model):
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, unique=True)
    address = models.TextField()
    age = models.IntegerField()
    photo = models.FileField(upload_to='photo/', null=True)
    approved = models.PositiveIntegerField(default=0)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='dealer')


class ChatMessage(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"From {self.sender.username} to {self.receiver.username} at {self.timestamp}"
    

class Hub(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='hub')
    name = models.CharField(max_length=100, unique=True)
    phone = models.CharField(max_length=10, unique=True)
    address = models.TextField()
    state = models.CharField(max_length=100)
    area = models.CharField(max_length=100)
    pincode = models.CharField(max_length=6)
    district = models.CharField(max_length=100)

    def __str__(self):
        return self.name

class Branch(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='branch')
    hub = models.ForeignKey(Hub, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=100,unique=True)
    phone = models.CharField(max_length=10,unique=True)
    address = models.TextField()
    state = models.CharField(max_length=100)
    area = models.CharField(max_length=100)
    pincode = models.CharField(max_length=6)
    district = models.CharField(max_length=100)

    def __str__(self):
        return self.name

class DeliveryAgent(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='delivery_agent')
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=10,unique=True)
    address = models.TextField()
    vehicle_number = models.CharField(max_length=255)
    license = models.ImageField(upload_to='license/')
    is_active = models.BooleanField(default=True)
    joined_on = models.DateField(auto_now_add=True)

class DispatchTracker(models.Model):
    purchase = models.OneToOneField('Purchase', on_delete=models.CASCADE, related_name='dispatch')
    hub = models.ForeignKey(Hub, on_delete=models.SET_NULL, null=True, blank=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, blank=True)
    delivery_agent = models.ForeignKey(DeliveryAgent, on_delete=models.SET_NULL, null=True, blank=True)
    STATUS_CHOICES = [
        ('Ready to Dispatch', 'Ready to Dispatch'),
        ('In Transit to Branch', 'In Transit to Branch'),
        ('Arrived at Branch', 'Arrived at Branch'),
        ('Out for Delivery', 'Out for Delivery'),
        ('Delivered', 'Delivered'),
    ]
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Ready to Dispatch')
    actual_delivery_datetime = models.DateTimeField(null=True, blank=True) 
    def __str__(self):
        return f"Dispatch for Purchase #{self.purchase.id}"