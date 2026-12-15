from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.crypto import get_random_string


class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    icon = models.CharField(max_length=8, default="🛍️", help_text="Emoji shown in the category strip")
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:140]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"{reverse('product_list')}?category={self.slug}"


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    brand = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    highlights = models.TextField(blank=True, help_text="One bullet point per line")
    keywords = models.CharField(
        max_length=255, blank=True,
        help_text="Extra search words, space separated (e.g. 'mobile phone smartphone 5g')",
    )
    price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("1"))]
    )
    mrp = models.DecimalField(
        max_digits=10, decimal_places=2, blank=True, null=True,
        help_text="Original price (struck through). Leave empty for no discount.",
    )
    stock = models.PositiveIntegerField(default=0)
    image_url = models.URLField(blank=True, max_length=500)
    rating = models.DecimalField(
        max_digits=3, decimal_places=1, default=0,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    rating_count = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False, help_text="Show on the home page")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["slug"]), models.Index(fields=["price"])]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:200] or "product"
            slug = base
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{get_random_string(4).lower()}"
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("product_detail", args=[self.slug])

    # ------------------------------------------------------------------ #
    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def discount_percent(self):
        if self.mrp and self.mrp > self.price:
            return int(round((self.mrp - self.price) / self.mrp * 100))
        return 0

    @property
    def rating_percent(self):
        """0-100, used to draw the star bar in templates."""
        return int(Decimal(self.rating) / Decimal("5") * 100)

    @property
    def highlight_list(self):
        return [line.strip() for line in self.highlights.splitlines() if line.strip()]


class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    title = models.CharField(max_length=140, blank=True)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["product", "user"], name="one_review_per_user_product")
        ]

    def __str__(self):
        return f"{self.product} — {self.rating}★ by {self.user}"


class Cart(models.Model):
    """A cart belongs either to a logged-in user or to a guest session."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="cart", null=True, blank=True,
    )
    session_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart({self.user or self.session_key})"

    # ------------------------------------------------------------------ #
    @classmethod
    def for_request(cls, request):
        """Return the cart for this request, merging a guest cart on login."""
        if request.user.is_authenticated:
            cart, _ = cls.objects.get_or_create(user=request.user, defaults={"session_key": None})
            key = request.session.session_key
            if key:
                guest = cls.objects.filter(session_key=key, user__isnull=True).first()
                if guest:
                    for item in guest.items.select_related("product"):
                        existing = cart.items.filter(product=item.product).first()
                        if existing:
                            existing.quantity += item.quantity
                            existing.save(update_fields=["quantity"])
                        else:
                            item.cart = cart
                            item.save(update_fields=["cart"])
                    guest.delete()
            return cart

        if not request.session.session_key:
            request.session.create()
        cart, _ = cls.objects.get_or_create(
            session_key=request.session.session_key, user__isnull=True
        )
        if request.session.get("cart_id") != cart.pk:
            request.session["cart_id"] = cart.pk
        return cart

    @property
    def items_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self):
        return sum((item.line_total for item in self.items.all()), Decimal("0.00"))

    @property
    def shipping(self):
        if not self.items.exists():
            return Decimal("0.00")
        subtotal = self.subtotal
        if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD):
            return Decimal("0.00")
        return Decimal(settings.SHIPPING_FEE)

    @property
    def total(self):
        return self.subtotal + self.shipping


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cart", "product"], name="one_row_per_product_per_cart")
        ]

    def __str__(self):
        return f"{self.quantity} x {self.product}"

    @property
    def line_total(self):
        return self.product.price * self.quantity


class WishlistItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist"
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="wishlisted_by")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-added_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="one_wishlist_row_per_product")
        ]

    def __str__(self):
        return f"{self.user} ♥ {self.product}"


def generate_order_number():
    return f"SK{timezone.now():%y%m%d}{get_random_string(6, '0123456789ABCDEF').upper()}"


class Order(models.Model):
    STATUS_PENDING = "pending"
    STATUS_PAID = "paid"
    STATUS_SHIPPED = "shipped"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending payment"),
        (STATUS_PAID, "Confirmed"),
        (STATUS_SHIPPED, "Shipped"),
        (STATUS_DELIVERED, "Delivered"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    PAYMENT_RAZORPAY = "razorpay"
    PAYMENT_COD = "cod"
    PAYMENT_CHOICES = [
        (PAYMENT_RAZORPAY, "UPI / Card / Netbanking (Razorpay)"),
        (PAYMENT_COD, "Cash on Delivery"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        related_name="orders", null=True, blank=True,
    )
    order_number = models.CharField(max_length=20, unique=True, default=generate_order_number)

    full_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=15)
    address_line = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    shipping = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default=PAYMENT_RAZORPAY)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    is_paid = models.BooleanField(default=False)

    razorpay_order_id = models.CharField(max_length=64, blank=True)
    razorpay_payment_id = models.CharField(max_length=64, blank=True)
    razorpay_signature = models.CharField(max_length=128, blank=True)
    payment_error = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.order_number} — {self.full_name}"

    @property
    def items_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def can_be_paid(self):
        return (
            self.payment_method == self.PAYMENT_RAZORPAY
            and not self.is_paid
            and self.status != self.STATUS_CANCELLED
        )

    def mark_paid(self, payment_id="", signature=""):
        self.is_paid = True
        self.status = self.STATUS_PAID
        self.paid_at = timezone.now()
        if payment_id:
            self.razorpay_payment_id = payment_id
        if signature:
            self.razorpay_signature = signature
        self.save(update_fields=[
            "is_paid", "status", "paid_at", "razorpay_payment_id", "razorpay_signature",
        ])

    def restore_stock(self):
        """Give the reserved units back (used when a payment is cancelled)."""
        for item in self.items.select_related("product"):
            if item.product:
                Product.objects.filter(pk=item.product_id).update(
                    stock=models.F("stock") + item.quantity
                )


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField(max_length=200)
    product_slug = models.CharField(max_length=220, blank=True)
    image_url = models.URLField(blank=True, max_length=500)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"

    @property
    def line_total(self):
        return self.price * self.quantity
