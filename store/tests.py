"""Tests for the storefront flows: catalogue, cart, wishlist, checkout, payment."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Cart, CartItem, Category, Order, Product, Review, WishlistItem


class BaseStoreTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Mobiles", icon="📱")
        cls.other_category = Category.objects.create(name="Books", icon="📚")
        cls.product = Product.objects.create(
            category=cls.category, name="Nexus X5 5G", brand="Nexus",
            price=Decimal("18999.00"), mrp=Decimal("22999.00"), stock=10,
            rating=Decimal("4.3"), rating_count=12, is_featured=True,
            description="A good phone",
        )
        cls.cheap = Product.objects.create(
            category=cls.other_category, name="Atomic Habits", brand="Fiction House",
            price=Decimal("449.00"), mrp=Decimal("799.00"), stock=5, rating=Decimal("4.7"),
        )
        cls.out_of_stock = Product.objects.create(
            category=cls.category, name="Old Phone", price=Decimal("999.00"), stock=0,
        )
        cls.user = User.objects.create_user(
            username="rohit", password="Str0ngPass!23", email="rohit@example.com",
            first_name="Rohit",
        )


class CatalogueTests(BaseStoreTest):
    def test_home_page_renders_products(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nexus X5 5G")
        self.assertContains(response, "Today's deals")

    def test_search_filters_products(self):
        response = self.client.get(reverse("product_list"), {"q": "atomic"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Atomic Habits")
        self.assertNotContains(response, "Nexus X5 5G")

    def test_category_and_price_filter(self):
        response = self.client.get(
            reverse("product_list"), {"category": "mobiles", "max_price": "20000"}
        )
        self.assertContains(response, "Nexus X5 5G")
        self.assertNotContains(response, "Atomic Habits")

    def test_sort_price_low_to_high(self):
        response = self.client.get(reverse("product_list"), {"sort": "price_low"})
        products = list(response.context["products"])
        prices = [p.price for p in products]
        self.assertEqual(prices, sorted(prices))

    def test_product_detail_and_discount(self):
        response = self.client.get(self.product.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Product description")
        self.assertContains(response, "You save 17%")
        self.assertEqual(self.product.discount_percent, 17)

    def test_out_of_stock_product_shows_out_of_stock(self):
        response = self.client.get(self.out_of_stock.get_absolute_url())
        self.assertContains(response, "Currently out of stock")


class CartTests(BaseStoreTest):
    def test_add_to_cart_creates_item(self):
        self.client.post(reverse("cart_add", args=[self.product.id]), {"quantity": 2})
        cart = Cart.objects.first()
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(cart.items.first().quantity, 2)
        self.assertEqual(cart.subtotal, Decimal("37998.00"))
        # Subtotal over the free-shipping threshold -> no shipping fee
        self.assertEqual(cart.shipping, Decimal("0.00"))

    def test_shipping_fee_below_threshold(self):
        self.client.post(reverse("cart_add", args=[self.cheap.id]), {"quantity": 1})
        cart = Cart.objects.first()
        self.assertEqual(cart.shipping, Decimal("49.00"))
        self.assertEqual(cart.total, Decimal("498.00"))

    def test_adding_same_product_increments_quantity(self):
        self.client.post(reverse("cart_add", args=[self.product.id]), {"quantity": 1})
        self.client.post(reverse("cart_add", args=[self.product.id]), {"quantity": 3})
        cart = Cart.objects.first()
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(cart.items.first().quantity, 4)

    def test_quantity_capped_at_stock(self):
        self.client.post(reverse("cart_add", args=[self.cheap.id]), {"quantity": 99})
        cart = Cart.objects.first()
        self.assertEqual(cart.items.first().quantity, 5)

    def test_cart_update_and_remove(self):
        self.client.post(reverse("cart_add", args=[self.product.id]), {"quantity": 1})
        item = Cart.objects.first().items.first()
        self.client.post(reverse("cart_update", args=[item.id]), {"quantity": 3})
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)

        self.client.post(reverse("cart_update", args=[item.id]), {"action": "remove"})
        self.assertEqual(Cart.objects.first().items.count(), 0)

    def test_out_of_stock_cannot_be_added(self):
        response = self.client.post(
            reverse("cart_add", args=[self.out_of_stock.id]), {"quantity": 1}, follow=True
        )
        self.assertEqual(CartItem.objects.count(), 0)
        self.assertContains(response, "out of stock")


class WishlistTests(BaseStoreTest):
    def test_wishlist_requires_login(self):
        response = self.client.post(reverse("wishlist_toggle", args=[self.product.id]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_wishlist_toggle_add_and_remove(self):
        self.client.force_login(self.user)
        self.client.post(reverse("wishlist_toggle", args=[self.product.id]))
        self.assertTrue(WishlistItem.objects.filter(user=self.user, product=self.product).exists())

        self.client.post(reverse("wishlist_toggle", args=[self.product.id]))
        self.assertFalse(WishlistItem.objects.filter(user=self.user, product=self.product).exists())


class CheckoutTests(BaseStoreTest):
    ADDRESS = {
        "full_name": "Rohit Kumar Prajapati",
        "phone": "9876543210",
        "email": "rohit@example.com",
        "address_line": "12 MG Road",
        "address_line2": "Near metro station",
        "city": "Lucknow",
        "state": "Uttar Pradesh",
        "pincode": "226001",
    }

    def setUp(self):
        self.client.force_login(self.user)
        self.client.post(reverse("cart_add", args=[self.product.id]), {"quantity": 1})

    def test_checkout_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("checkout"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_cod_order_flow(self):
        response = self.client.post(
            reverse("place_order"), {**self.ADDRESS, "payment_method": "cod"}
        )
        order = Order.objects.first()
        self.assertIsNotNone(order)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(order.status, Order.STATUS_PENDING)
        self.assertFalse(order.is_paid)
        self.assertEqual(order.total, Decimal("18999.00"))
        self.assertEqual(order.items.count(), 1)

        # stock was reserved
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 9)
        # cart was emptied
        self.assertEqual(Cart.objects.filter(user=self.user).first().items.count(), 0)

    def test_razorpay_order_goes_to_payment_page_then_demo_payment(self):
        response = self.client.post(
            reverse("place_order"), {**self.ADDRESS, "payment_method": "razorpay"}
        )
        order = Order.objects.first()
        self.assertRedirects(response, reverse("payment_page", args=[order.order_number]))

        page = self.client.get(reverse("payment_page", args=[order.order_number]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Simulate successful payment")

        verify = self.client.post(reverse("payment_verify"), {
            "order_number": order.order_number, "demo": "1",
        })
        order.refresh_from_db()
        self.assertTrue(order.is_paid)
        self.assertEqual(order.status, Order.STATUS_PAID)
        self.assertRedirects(verify, reverse("order_success", args=[order.order_number]))

    def test_payment_verify_rejects_bad_signature(self):
        self.client.post(reverse("place_order"), {**self.ADDRESS, "payment_method": "razorpay"})
        order = Order.objects.first()
        order.razorpay_order_id = "order_test123"
        order.save(update_fields=["razorpay_order_id"])

        response = self.client.post(reverse("payment_verify"), {
            "order_number": order.order_number,
            "razorpay_order_id": "order_test123",
            "razorpay_payment_id": "pay_test123",
            "razorpay_signature": "deadbeef",
        })
        order.refresh_from_db()
        self.assertFalse(order.is_paid)
        # A plain form post is redirected back to the payment page with an error message
        self.assertRedirects(response, reverse("payment_page", args=[order.order_number]))

    def test_invalid_phone_is_rejected(self):
        response = self.client.post(
            reverse("place_order"),
            {**self.ADDRESS, "phone": "12345", "payment_method": "cod"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)
        self.assertContains(response, "valid 10-digit")

    def test_orders_page_lists_order(self):
        self.client.post(reverse("place_order"), {**self.ADDRESS, "payment_method": "cod"})
        order = Order.objects.first()
        response = self.client.get(reverse("orders"))
        self.assertContains(response, order.order_number)

    def test_payment_cancel_restores_stock(self):
        self.client.post(reverse("place_order"), {**self.ADDRESS, "payment_method": "razorpay"})
        order = Order.objects.first()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 9)

        self.client.post(reverse("payment_cancel", args=[order.order_number]))
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_CANCELLED)
        self.assertEqual(self.product.stock, 10)


class ReviewTests(BaseStoreTest):
    def test_review_requires_login(self):
        response = self.client.post(reverse("review_add", args=[self.product.slug]), {
            "rating": 5, "title": "Great", "comment": "Really good phone for the price.",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Review.objects.count(), 0)

    def test_review_updates_product_rating(self):
        self.client.force_login(self.user)
        self.client.post(reverse("review_add", args=[self.product.slug]), {
            "rating": 3, "title": "Okay", "comment": "Battery could be better.",
        })
        self.assertEqual(Review.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.rating, Decimal("3.0"))
        self.assertEqual(self.product.rating_count, 1)

    def test_second_review_updates_instead_of_duplicating(self):
        self.client.force_login(self.user)
        self.client.post(reverse("review_add", args=[self.product.slug]), {
            "rating": 3, "title": "Okay", "comment": "Battery could be better.",
        })
        self.client.post(reverse("review_add", args=[self.product.slug]), {
            "rating": 5, "title": "Updated", "comment": "Changed my mind, it is great.",
        })
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(Review.objects.first().rating, 5)


class AuthTests(BaseStoreTest):
    def test_signup_logs_user_in(self):
        response = self.client.post(reverse("signup"), {
            "first_name": "Anita",
            "username": "anita",
            "email": "anita@example.com",
            "password1": "Str0ngPass!23",
            "password2": "Str0ngPass!23",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="anita").exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), User.objects.get(username="anita").id)

    def test_login_page_works(self):
        response = self.client.post(reverse("login"), {
            "username": "rohit", "password": "Str0ngPass!23",
        })
        self.assertEqual(response.status_code, 302)

    def test_profile_requires_login(self):
        response = self.client.get(reverse("profile"))
        self.assertIn(reverse("login"), response.url)


class GuestCartMergeTests(BaseStoreTest):
    def test_guest_cart_merges_on_login(self):
        self.client.post(reverse("cart_add", args=[self.product.id]), {"quantity": 2})
        self.client.post(reverse("login"), {"username": "rohit", "password": "Str0ngPass!23"})
        cart = Cart.objects.filter(user=self.user).first()
        self.assertIsNotNone(cart)
        self.assertEqual(cart.items.first().quantity, 2)
