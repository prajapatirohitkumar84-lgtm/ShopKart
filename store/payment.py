"""Razorpay integration (test mode friendly).

Everything Razorpay-related lives here so the rest of the code never talks to the
SDK directly. If the keys are missing the site falls back to a demo payment
button, so the full checkout flow can be walked through without an account.
"""

import hashlib
import hmac
import logging
from decimal import Decimal

from django.conf import settings

logger = logging.getLogger(__name__)

try:  # the SDK is optional at runtime so the site boots without it
    import razorpay
except ImportError:  # pragma: no cover
    razorpay = None


class PaymentError(Exception):
    """Raised when Razorpay cannot create an order."""


def is_configured() -> bool:
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET and razorpay)


def demo_mode() -> bool:
    """No keys -> the payment page offers a simulated success button."""
    return not is_configured()


def _client():
    if razorpay is None:
        raise PaymentError("razorpay python package is not installed (pip install razorpay).")
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def amount_in_paise(amount) -> int:
    return int((Decimal(amount) * 100).to_integral_value())


def create_order(order):
    """Create the matching order on Razorpay and return its id."""
    payload = {
        "amount": amount_in_paise(order.total),
        "currency": settings.RAZORPAY_CURRENCY,
        "receipt": order.order_number,
        "notes": {"order_number": order.order_number, "customer": order.full_name},
    }
    try:
        rz_order = _client().order.create(payload)
    except PaymentError:
        raise
    except Exception as exc:  # network / auth / validation error from Razorpay
        logger.exception("Razorpay order creation failed for %s", order.order_number)
        raise PaymentError(str(exc)) from exc
    return rz_order["id"]


def verify_signature(razorpay_order_id: str, razorpay_payment_id: str, signature: str) -> bool:
    """HMAC-SHA256 check exactly as Razorpay documents it."""
    if not (razorpay_order_id and razorpay_payment_id and signature):
        return False
    if not settings.RAZORPAY_KEY_SECRET:
        return False
    message = f"{razorpay_order_id}|{razorpay_payment_id}".encode()
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode(), message, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def public_key() -> str:
    return settings.RAZORPAY_KEY_ID
