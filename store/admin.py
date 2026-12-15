from django.contrib import admin, messages
from django.db.models import F

from .models import (
    Cart, CartItem, Category, Order, OrderItem, Product, Review, WishlistItem,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "icon", "product_count")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_count=F("products__id"))

    @admin.display(description="Products")
    def product_count(self, obj):
        return obj.products.count()


class ReviewInline(admin.TabularInline):
    model = Review
    extra = 0
    readonly_fields = ("user", "rating", "title", "comment", "created_at")
    can_delete = True


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name", "brand", "category", "price", "mrp", "stock", "rating",
        "is_featured", "is_active",
    )
    list_editable = ("price", "stock", "is_featured", "is_active")
    list_filter = ("category", "is_featured", "is_active", "brand")
    search_fields = ("name", "brand", "description", "keywords")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("rating", "rating_count", "created_at", "updated_at")
    list_per_page = 30
    inlines = [ReviewInline]
    fieldsets = (
        ("Basics", {"fields": ("category", "name", "slug", "brand", "description", "highlights", "keywords")}),
        ("Pricing & stock", {"fields": ("price", "mrp", "stock")}),
        ("Media & ratings", {"fields": ("image_url", "rating", "rating_count")}),
        ("Visibility", {"fields": ("is_featured", "is_active", "created_at", "updated_at")}),
    )


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("product__name", "user__username", "comment")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product", "product_name", "price", "quantity", "line_total")

    @admin.display(description="Line total")
    def line_total(self, obj):
        return obj.line_total


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number", "full_name", "total", "payment_method", "status",
        "is_paid", "created_at",
    )
    list_filter = ("status", "payment_method", "is_paid", "created_at")
    search_fields = ("order_number", "full_name", "email", "phone", "razorpay_payment_id")
    readonly_fields = (
        "order_number", "user", "subtotal", "shipping", "total",
        "razorpay_order_id", "razorpay_payment_id", "razorpay_signature",
        "payment_error", "created_at", "paid_at",
    )
    inlines = [OrderItemInline]
    date_hierarchy = "created_at"
    actions = ["mark_shipped", "mark_delivered"]

    @admin.action(description="Mark selected orders as shipped")
    def mark_shipped(self, request, queryset):
        updated = queryset.update(status=Order.STATUS_SHIPPED)
        self.message_user(request, f"{updated} order(s) marked shipped.", messages.SUCCESS)

    @admin.action(description="Mark selected orders as delivered")
    def mark_delivered(self, request, queryset):
        updated = queryset.update(status=Order.STATUS_DELIVERED)
        self.message_user(request, f"{updated} order(s) marked delivered.", messages.SUCCESS)


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("__str__", "user", "session_key", "updated_at")
    search_fields = ("user__username", "session_key")
    inlines = [CartItemInline]


@admin.register(WishlistItem)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "added_at")
    search_fields = ("user__username", "product__name")
