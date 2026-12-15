from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    # Storefront
    path("", views.home, name="home"),
    path("products/", views.product_list, name="product_list"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
    path("product/<slug:slug>/review/", views.review_add, name="review_add"),

    # Cart
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:item_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:item_id>/", views.cart_remove, name="cart_remove"),

    # Wishlist
    path("wishlist/", views.wishlist, name="wishlist"),
    path("wishlist/toggle/<int:product_id>/", views.wishlist_toggle, name="wishlist_toggle"),

    # Checkout + payment
    path("checkout/", views.checkout, name="checkout"),
    path("checkout/place/", views.place_order, name="place_order"),
    path("payment/verify/", views.payment_verify, name="payment_verify"),
    path("payment/<str:order_number>/", views.payment_page, name="payment_page"),
    path("payment/cancel/<str:order_number>/", views.payment_cancel, name="payment_cancel"),
    path("order/<str:order_number>/success/", views.order_success, name="order_success"),

    # Orders
    path("orders/", views.orders, name="orders"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),

    # Account
    path("signup/", views.signup, name="signup"),
    path("profile/", views.profile, name="profile"),
    path("login/", auth_views.LoginView.as_view(template_name="store/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
