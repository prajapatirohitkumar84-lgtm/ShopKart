import json
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import payment
from .forms import CheckoutForm, ReviewForm, SignUpForm
from .models import (
    Cart, CartItem, Category, Order, OrderItem, Product, Review, WishlistItem,
)

SORT_OPTIONS = {
    "relevance": ("-is_featured", "-created_at"),
    "price_low": ("price",),
    "price_high": ("-price",),
    "rating": ("-rating", "-rating_count"),
    "newest": ("-created_at",),
    "discount": ("-mrp",),
}


# --------------------------------------------------------------------------- #
# Home + catalogue
# --------------------------------------------------------------------------- #
def home(request):
    categories = Category.objects.annotate(product_count=Count("products"))
    featured = Product.objects.filter(is_active=True, is_featured=True)[:12]
    deals = (
        Product.objects.filter(is_active=True, mrp__isnull=False)
        .filter(mrp__gt=F("price"))
        .order_by("-mrp")[:8]
    )
    latest = Product.objects.filter(is_active=True).order_by("-created_at")[:8]
    return render(request, "store/home.html", {
        "categories": categories,
        "featured": featured,
        "deals": deals,
        "latest": latest,
    })


def product_list(request):
    products = Product.objects.filter(is_active=True).select_related("category")

    q = (request.GET.get("q") or "").strip()
    category_slug = (request.GET.get("category") or "").strip()
    min_price = request.GET.get("min_price") or ""
    max_price = request.GET.get("max_price") or ""
    min_rating = request.GET.get("rating") or ""
    sort = request.GET.get("sort") or "relevance"
    in_stock_only = request.GET.get("in_stock") == "1"

    if q:
        products = products.filter(
            Q(name__icontains=q)
            | Q(brand__icontains=q)
            | Q(description__icontains=q)
            | Q(highlights__icontains=q)
            | Q(keywords__icontains=q)
            | Q(category__name__icontains=q)
        )

    category = None
    if category_slug:
        category = Category.objects.filter(slug=category_slug).first()
        if category:
            products = products.filter(category=category)

    if min_price:
        try:
            products = products.filter(price__gte=Decimal(min_price))
        except (InvalidOperation, TypeError):
            min_price = ""
    if max_price:
        try:
            products = products.filter(price__lte=Decimal(max_price))
        except (InvalidOperation, TypeError):
            max_price = ""
    if min_rating:
        try:
            products = products.filter(rating__gte=Decimal(min_rating))
        except (InvalidOperation, TypeError):
            min_rating = ""
    if in_stock_only:
        products = products.filter(stock__gt=0)

    products = products.order_by(*SORT_OPTIONS.get(sort, SORT_OPTIONS["relevance"]))

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    querystring = request.GET.copy()
    querystring.pop("page", None)

    return render(request, "store/product_list.html", {
        "page_obj": page_obj,
        "products": page_obj.object_list,
        "total_count": paginator.count,
        "categories": Category.objects.all(),
        "selected_category": category,
        "q": q,
        "min_price": min_price,
        "max_price": max_price,
        "min_rating": min_rating,
        "in_stock_only": in_stock_only,
        "sort": sort,
        "base_query": querystring.urlencode(),
    })


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.select_related("category"), slug=slug, is_active=True)
    reviews = product.reviews.select_related("user")
    related = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(pk=product.pk)[:8]
    )

    my_review = None
    if request.user.is_authenticated:
        my_review = reviews.filter(user=request.user).first()

    in_wishlist = False
    if request.user.is_authenticated:
        in_wishlist = WishlistItem.objects.filter(user=request.user, product=product).exists()

    return render(request, "store/product_detail.html", {
        "product": product,
        "reviews": reviews[:10],
        "review_count": reviews.count(),
        "related": related,
        "my_review": my_review,
        "in_wishlist": in_wishlist,
        "form": ReviewForm(),
    })


@login_required
@require_POST
def review_add(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    form = ReviewForm(request.POST)
    if form.is_valid():
        review, created = Review.objects.update_or_create(
            product=product, user=request.user,
            defaults={
                "rating": int(form.cleaned_data["rating"]),
                "title": form.cleaned_data["title"],
                "comment": form.cleaned_data["comment"],
            },
        )
        stats = product.reviews.aggregate(avg=Avg("rating"), n=Count("id"))
        product.rating = round(Decimal(str(stats["avg"] or 0)), 1)
        product.rating_count = stats["n"] or 0
        product.save(update_fields=["rating", "rating_count"])
        messages.success(request, "Thanks — your review is saved." if created else "Your review was updated.")
    else:
        messages.error(request, "Review not saved. Please check the fields below.")
    return redirect(product.get_absolute_url() + "#reviews")


# --------------------------------------------------------------------------- #
# Cart
# --------------------------------------------------------------------------- #
def cart_detail(request):
    cart = Cart.for_request(request)
    return render(request, "store/cart.html", {"cart": cart})


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    try:
        quantity = max(1, int(request.POST.get("quantity", 1)))
    except (TypeError, ValueError):
        quantity = 1

    if not product.in_stock:
        messages.error(request, f"{product.name} is out of stock right now.")
        return redirect(product.get_absolute_url())

    cart = Cart.for_request(request)
    item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, defaults={"quantity": 0}
    )
    new_quantity = item.quantity + quantity
    if new_quantity > product.stock:
        new_quantity = product.stock
        messages.warning(
            request, f"Only {product.stock} unit(s) of {product.name} left in stock."
        )
    item.quantity = new_quantity
    item.save()

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "cart_count": cart.items_count,
            "message": f"Added to cart: {product.name}",
        })

    messages.success(request, f"Added to cart: {product.name}")
    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect("cart_detail")


@require_POST
def cart_update(request, item_id):
    item = get_object_or_404(CartItem.objects.select_related("product"), pk=item_id)
    action = request.POST.get("action")
    try:
        quantity = int(request.POST.get("quantity", item.quantity))
    except (TypeError, ValueError):
        quantity = item.quantity

    if action == "remove":
        item.delete()
        messages.info(request, "Item removed from cart.")
    else:
        if quantity < 1:
            item.delete()
            messages.info(request, "Item removed from cart.")
        else:
            if quantity > item.product.stock:
                quantity = item.product.stock
                messages.warning(request, f"Only {item.product.stock} unit(s) available.")
            item.quantity = quantity
            item.save(update_fields=["quantity"])
    return redirect("cart_detail")


@require_POST
def cart_remove(request, item_id):
    item = get_object_or_404(CartItem, pk=item_id)
    name = item.product.name
    item.delete()
    messages.info(request, f"Removed {name} from cart.")
    return redirect("cart_detail")


# --------------------------------------------------------------------------- #
# Wishlist
# --------------------------------------------------------------------------- #
@login_required
def wishlist(request):
    items = WishlistItem.objects.filter(user=request.user).select_related("product", "product__category")
    return render(request, "store/wishlist.html", {"items": items})


@login_required
@require_POST
def wishlist_toggle(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    item = WishlistItem.objects.filter(user=request.user, product=product).first()
    if item:
        item.delete()
        added = False
        messages.info(request, f"Removed {product.name} from your wishlist.")
    else:
        WishlistItem.objects.create(user=request.user, product=product)
        added = True
        messages.success(request, f"Saved {product.name} to your wishlist.")

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True, "added": added,
            "wishlist_count": request.user.wishlist.count(),
        })
    return redirect(request.POST.get("next") or product.get_absolute_url())


# --------------------------------------------------------------------------- #
# Checkout + payments
# --------------------------------------------------------------------------- #
def _prefill_from_user(user):
    return {
        "full_name": user.get_full_name() or user.first_name or user.username,
        "email": user.email,
    }


@login_required
def checkout(request):
    cart = Cart.for_request(request)
    if not cart.items.exists():
        messages.info(request, "Your cart is empty — add something first.")
        return redirect("cart_detail")

    last_order = Order.objects.filter(user=request.user).order_by("-created_at").first()
    initial = _prefill_from_user(request.user)
    if last_order:
        initial.update({
            "full_name": last_order.full_name,
            "email": last_order.email,
            "phone": last_order.phone,
            "address_line": last_order.address_line,
            "address_line2": last_order.address_line2,
            "city": last_order.city,
            "state": last_order.state,
            "pincode": last_order.pincode,
        })

    return render(request, "store/checkout.html", {
        "cart": cart,
        "form": CheckoutForm(initial=initial),
        "razorpay_configured": payment.is_configured(),
        "demo_mode": payment.demo_mode(),
    })


@login_required
@require_POST
def place_order(request):
    cart = Cart.for_request(request)
    if not cart.items.exists():
        messages.info(request, "Your cart is empty.")
        return redirect("cart_detail")

    form = CheckoutForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please correct the highlighted fields.")
        return render(request, "store/checkout.html", {
            "cart": cart,
            "form": form,
            "razorpay_configured": payment.is_configured(),
            "demo_mode": payment.demo_mode(),
        })

    payment_method = request.POST.get("payment_method", Order.PAYMENT_RAZORPAY)
    if payment_method not in dict(Order.PAYMENT_CHOICES):
        payment_method = Order.PAYMENT_RAZORPAY

    items = list(cart.items.select_related("product"))
    for item in items:
        if item.quantity > item.product.stock:
            messages.error(
                request,
                f"Only {item.product.stock} unit(s) of {item.product.name} available. "
                "Please update your cart.",
            )
            return redirect("cart_detail")

    order = Order.objects.create(
        user=request.user,
        subtotal=cart.subtotal,
        shipping=cart.shipping,
        total=cart.total,
        payment_method=payment_method,
        status=Order.STATUS_PENDING,
        **{k: form.cleaned_data[k] for k in (
            "full_name", "email", "phone", "address_line", "address_line2",
            "city", "state", "pincode",
        )},
    )
    for item in items:
        OrderItem.objects.create(
            order=order,
            product=item.product,
            product_name=item.product.name,
            product_slug=item.product.slug,
            image_url=item.product.image_url,
            price=item.product.price,
            quantity=item.quantity,
        )
        Product.objects.filter(pk=item.product_id).update(stock=F("stock") - item.quantity)

    cart.items.all().delete()

    if payment_method == Order.PAYMENT_COD:
        messages.success(request, "Order placed. Pay cash when it arrives.")
        return redirect("order_success", order_number=order.order_number)

    return redirect("payment_page", order_number=order.order_number)


@login_required
def payment_page(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    if order.is_paid:
        return redirect("order_success", order_number=order.order_number)
    if not order.can_be_paid:
        return redirect("order_success", order_number=order.order_number)

    rz_order_id = order.razorpay_order_id
    error = ""
    if payment.is_configured():
        if not rz_order_id:
            try:
                rz_order_id = payment.create_order(order)
                order.razorpay_order_id = rz_order_id
                order.save(update_fields=["razorpay_order_id"])
            except payment.PaymentError as exc:
                error = f"Razorpay could not start the payment: {exc}"
                order.payment_error = str(exc)
                order.save(update_fields=["payment_error"])

    return render(request, "store/payment.html", {
        "order": order,
        "rz_order_id": rz_order_id,
        "razorpay_key": payment.public_key(),
        "razorpay_configured": payment.is_configured(),
        "demo_mode": payment.demo_mode(),
        "error": error,
    })


@login_required
@require_POST
def payment_verify(request):
    """Called by the Razorpay checkout handler (or the demo button)."""
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    order_number = request.POST.get("order_number", "")
    order = get_object_or_404(Order, order_number=order_number, user=request.user)

    def respond(ok, message="", redirect_url=None, status=200):
        if is_ajax:
            payload = {"ok": ok, "message": message}
            if redirect_url:
                payload["redirect"] = redirect_url
            return JsonResponse(payload, status=status)
        if ok:
            messages.success(request, message or "Payment successful.")
            return redirect(redirect_url or reverse("order_success", args=[order.order_number]))
        messages.error(request, message or "Payment failed.")
        return redirect("payment_page", order_number=order.order_number)

    if order.is_paid:
        return respond(True, "Already paid.", reverse("order_success", args=[order.order_number]))

    demo = request.POST.get("demo") == "1"

    if demo:
        # Only reachable when no Razorpay keys are configured.
        if not payment.demo_mode():
            return respond(False, "Demo payment is disabled because Razorpay keys are set.", status=400)
        order.mark_paid(payment_id="DEMO_" + order.order_number)
        return respond(True, "Demo payment successful.", reverse("order_success", args=[order.order_number]))

    rz_order_id = request.POST.get("razorpay_order_id", "")
    rz_payment_id = request.POST.get("razorpay_payment_id", "")
    signature = request.POST.get("razorpay_signature", "")

    if not rz_order_id or rz_order_id != order.razorpay_order_id:
        return respond(False, "Payment does not match this order.", status=400)

    if not payment.verify_signature(rz_order_id, rz_payment_id, signature):
        order.payment_error = "Signature verification failed."
        order.save(update_fields=["payment_error"])
        return respond(False, "Payment signature verification failed.", status=400)

    order.mark_paid(payment_id=rz_payment_id, signature=signature)
    return respond(True, "Payment successful.", reverse("order_success", args=[order.order_number]))


@login_required
@require_POST
def payment_cancel(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    if not order.is_paid and order.status != Order.STATUS_CANCELLED:
        order.status = Order.STATUS_CANCELLED
        order.payment_error = request.POST.get("reason", "Cancelled by customer")[:500]
        order.save(update_fields=["status", "payment_error"])
        order.restore_stock()
        messages.warning(request, "Payment cancelled. The order was cancelled and stock restored.")
    return redirect("orders")


# --------------------------------------------------------------------------- #
# Orders
# --------------------------------------------------------------------------- #
@login_required
def order_success(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items"), order_number=order_number, user=request.user
    )
    return render(request, "store/order_success.html", {"order": order})


@login_required
def orders(request):
    order_qs = Order.objects.filter(user=request.user).prefetch_related("items")
    return render(request, "store/orders.html", {"orders": order_qs})


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items"), order_number=order_number, user=request.user
    )
    return render(request, "store/order_detail.html", {"order": order})


# --------------------------------------------------------------------------- #
# Auth + account
# --------------------------------------------------------------------------- #
def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome to {settings.RAZORPAY_COMPANY_NAME}, {user.first_name}!")
        return redirect(request.GET.get("next") or "home")
    return render(request, "store/signup.html", {"form": form})


@login_required
def profile(request):
    order_count = Order.objects.filter(user=request.user).count()
    return render(request, "store/profile.html", {"order_count": order_count})
