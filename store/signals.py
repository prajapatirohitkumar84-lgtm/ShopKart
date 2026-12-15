"""Signals: merge a guest cart into the user's cart when they log in."""

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .models import Cart


@receiver(user_logged_in)
def merge_guest_cart(sender, request, user, **kwargs):
    if request is None:
        return

    guest = None
    cart_id = request.session.get("cart_id")
    if cart_id:
        guest = Cart.objects.filter(pk=cart_id, user__isnull=True).first()

    if guest is None and request.session.session_key:
        guest = Cart.objects.filter(
            session_key=request.session.session_key, user__isnull=True
        ).first()

    if guest is None:
        return

    cart, _ = Cart.objects.get_or_create(user=user, defaults={"session_key": None})
    for item in guest.items.select_related("product"):
        existing = cart.items.filter(product=item.product).first()
        if existing:
            existing.quantity += item.quantity
            existing.save(update_fields=["quantity"])
        else:
            item.cart = cart
            item.save(update_fields=["cart"])
    guest.delete()
    request.session.pop("cart_id", None)
