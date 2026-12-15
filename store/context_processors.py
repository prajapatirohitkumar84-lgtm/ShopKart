from django.conf import settings

from .models import Cart, Category


def store_context(request):
    """Cart count, categories and footer data available in every template."""
    cart_count = 0
    cart_subtotal = 0
    try:
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        elif request.session.session_key:
            cart = Cart.objects.filter(
                session_key=request.session.session_key, user__isnull=True
            ).first()
        else:
            cart = None
        if cart:
            cart_count = cart.items_count
            cart_subtotal = cart.subtotal
    except Exception:  # database not migrated yet — keep pages renderable
        cart = None

    wishlist_count = 0
    if request.user.is_authenticated:
        wishlist_count = request.user.wishlist.count()

    return {
        "nav_categories": Category.objects.all()[:10],
        "cart_count": cart_count,
        "cart_subtotal": cart_subtotal,
        "wishlist_count": wishlist_count,
        "site_name": settings.RAZORPAY_COMPANY_NAME,
        "app_version": settings.APP_VERSION,
        "build_stamp": settings.BUILD_STAMP,
        "free_shipping_threshold": settings.FREE_SHIPPING_THRESHOLD,
        "razorpay_configured": bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET),
    }
