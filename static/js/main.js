/* Small progressive enhancements for the ShopKart storefront. */
(function () {
  "use strict";

  // Close the account dropdown when clicking outside it.
  document.addEventListener("click", function (event) {
    document.querySelectorAll("details.account-menu[open]").forEach(function (menu) {
      if (!menu.contains(event.target)) {
        menu.removeAttribute("open");
      }
    });
  });

  // Quantity selects submit their form on change (cart page).
  document.querySelectorAll("select[data-autosubmit]").forEach(function (select) {
    select.addEventListener("change", function () {
      select.form.submit();
    });
  });

  // Keep the cart badge in sync after an AJAX add-to-cart.
  window.updateCartBadge = function (count) {
    var badge = document.getElementById("cart-count");
    if (badge) {
      badge.textContent = count;
    }
  };
})();
