# ShopKart — Django e-commerce store

An Amazon-style online store built with Django 6 and plain HTML/CSS templates.
Real database, user accounts, cart, wishlist, orders and Razorpay payments in
test mode (UPI apps, cards, netbanking) plus cash on delivery.

## Features

- **Catalogue** — categories, product detail pages, search across name/brand/description,
  filters (category, price range, rating, in-stock), six sort orders, pagination.
- **Cart** — add, change quantity (capped at stock), remove, save for later, free
  shipping over ₹499 (else ₹49). Guest carts merge into the account on login.
- **Wishlist** — per-user, add/remove, move to cart.
- **Accounts** — signup, login, logout, profile, order history, order detail.
- **Checkout** — Indian address form with phone and PIN validation, order summary,
  stock reservation, order numbers like `SK261215AB12CD`.
- **Payments** — Razorpay checkout (UPI: BHIM, Google Pay, PhonePe, Paytm, Navi;
  cards; netbanking) with server-side HMAC signature verification, plus cash on
  delivery. Without API keys the payment page offers a **demo payment** button so
  the whole flow still works.
- **Reviews** — one review per user per product, product rating recalculated.
- **Admin** — product list with inline price/stock editing, order management with
  "mark shipped/delivered" actions, carts and wishlists.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # then edit .env (optional for a first run)
python manage.py migrate
python manage.py seed_data         # 8 categories + 41 demo products
python manage.py createsuperuser   # admin login for /admin/
python manage.py runserver
```

Open http://127.0.0.1:8000/ — the admin panel is at http://127.0.0.1:8000/admin/.

`settings.py` reads environment variables directly, so either `export` them or
run the server through a loader that reads `.env` (for example
`python-dotenv`'s CLI, `direnv`, or add `from dotenv import load_dotenv;
load_dotenv()` at the top of `config/settings.py`).

## Razorpay test mode

1. Create a free account at https://dashboard.razorpay.com/signup.
2. Make sure the dashboard is in **Test mode** (toggle at the top).
3. Open **Settings → API keys → Generate key** and copy the key id and secret.
4. Put them in `.env`:

   ```
   RAZORPAY_KEY_ID=rzp_test_xxxxxxxxxxxxxx
   RAZORPAY_KEY_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx
   ```

5. Restart the server. Checkout now opens the real Razorpay window.

### Test payment details (Razorpay test mode)

| Method | How to pay |
| --- | --- |
| UPI | Enter `success@razorpay` and approve — payment succeeds |
| UPI (failure case) | Enter `failure@razorpay` — payment fails |
| Card | `4111 1111 1111 1111`, any future expiry, any CVV |
| Netbanking | Pick any bank and complete the test flow |

No real money moves in test mode. Payment ids start with `pay_` and are stored on
the order (`order_detail.html` shows the id).

How the flow works:

1. `place_order` creates the order, reserves stock and empties the cart.
2. `payment_page` creates a Razorpay order (`razorpay_order_id`) and renders
   checkout.js with that id.
3. Razorpay returns `razorpay_payment_id` + `razorpay_signature`.
4. `payment_verify` recomputes the HMAC-SHA256 of `order_id|payment_id` with your
   key secret; only a match marks the order paid.

> **Note on UPI intent:** the list of UPI apps inside the Razorpay window is
> controlled by Razorpay, not by this code. To show a specific app you need that
> app enabled on your Razorpay account; `method: { upi: true }` style
> configuration is done on the Razorpay dashboard side.

## Project layout

```
config/            settings, root urls, wsgi/asgi
store/
  models.py        Category, Product, Review, Cart, CartItem, WishlistItem, Order, OrderItem
  views.py         storefront, cart, checkout, payment, orders, account
  payment.py       all Razorpay calls + signature check
  forms.py         signup, address, review forms
  admin.py         admin panel configuration
  urls.py          all routes
  tests.py         25 tests covering the flows above
  management/commands/seed_data.py
templates/         base layout + store pages
static/            css/style.css, js/main.js
```

## Tests

```bash
python manage.py test
```

Covers search/filters/sorting, cart maths and stock caps, guest-cart merge,
wishlist, COD and Razorpay order flows, signature rejection, stock restore on
cancel, reviews and signup.

## Switching to PostgreSQL

```
DB_ENGINE=postgres
DB_NAME=shopkart
DB_USER=postgres
DB_PASSWORD=yourpassword
DB_HOST=localhost
DB_PORT=5432
```

and `pip install psycopg[binary]`, then `python manage.py migrate`.

## Deploy on Render (free plan)

Repo me `render.yaml` (blueprint) aur `build.sh` ready hain.

1. Render par account banaiye aur GitHub connect kariye.
2. **New +** → **Blueprint** → repo `ShopKart` chuniye → **Apply**.
3. `DATABASE_URL` maanga jayega — Postgres connection string daaliye (neeche dekhiye).
4. `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` daaliye (live keys ke liye KYC complete hona chahiye).
5. Chahiye to `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD`
   daal dijiye — pehle deploy par admin apne aap ban jayega.
6. Deploy ke baad `https://<service-naam>.onrender.com/admin/` par login kariye.

### Database — free options

| Option | Free? | Expiry |
| --- | --- | --- |
| Neon Postgres | Yes (0.5 GB) | Expire nahi hota |
| Supabase Postgres | Yes (500 MB) | 1 week idle par pause |
| Render Postgres | Yes (1 GB) | **30 din me expire**, 14 din grace, phir delete |

Isliye live store ke liye **Neon** ya **Supabase** theek hai. `DATABASE_URL` format:

```
postgresql://user:password@host/dbname?sslmode=require
```

### Free plan ki limitations (Render docs)

- Free web service 15 minute bina traffic ke so jaata hai; agli request par ~1 minute me uthta hai.
- Free service ka filesystem ephemeral hai — SQLite wahan kaam nahi karega, Postgres zaroori hai.
- 750 free instance hours per month per workspace.
- Live payments lene se pehle paid instance (ya at least paid DB) par jaana behtar hai, warna
  spin-down ke waqt checkout slow ho sakta hai.

### Live Razorpay ke liye

1. Razorpay dashboard me KYC complete karke **Live mode** on kariye.
2. Live keys Render ke environment variables me daaliye (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`).
3. Razorpay dashboard me webhook add kariye: `https://<aapka-domain>/payment/verify/` — signature
   check pehle se code me hai, webhook extra safety ke liye hai.

## Deploy on Oracle Cloud (Always Free VM)

`deploy/oracle/` folder me ready files hain: `setup.sh`, `shopkart.service` (systemd) aur
`nginx-shopkart.conf`.

1. Oracle Cloud par **Always Free** Ubuntu VM banaiye (2 vCPU/1 GB ka ARM ya AMD micro).
   Public IP note kar lijiye aur SSH key download kariye.
2. SSH se login kariye: `ssh ubuntu@<public-ip>`
3. Repo clone karke script chalaiye:

   ```bash
   git clone https://github.com/prajapatirohitkumar84-lgtm/ShopKart.git
   cd ShopKart
   bash deploy/oracle/setup.sh
   ```

4. Pehli baar script `.env` bana kar ruk jayegi. Usme values bhariye
   (`DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DATABASE_URL`,
   Razorpay keys, superuser vars) aur script dobara chalaiye.
5. Oracle console → VCN → **Security List** me ingress rules add kariye:
   port **80** aur **443**, source `0.0.0.0/0`. (Server ke iptables me bhi script ports khol deta hai.)
6. Domain ka A record VM ke public IP par point kariye, phir HTTPS:

   ```bash
   sudo apt-get install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d aapka-domain.com -d www.aapka-domain.com
   ```

Useful commands:

```bash
sudo systemctl status shopkart     # app chal raha hai?
sudo journalctl -u shopkart -n 50  # logs
sudo systemctl restart shopkart    # restart
cd ~/ShopKart && git pull && ./.venv/bin/pip install -r requirements.txt \
  && ./.venv/bin/python manage.py migrate && sudo systemctl restart shopkart   # update
```

## Before going live

- Set `DJANGO_DEBUG=False` and a real `DJANGO_SECRET_KEY`.
- Set `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` to your domain.
- Move to PostgreSQL and run `python manage.py collectstatic` behind a web server.
- Use live Razorpay keys and add a webhook (`payment.captured`) as a second line
  of defence alongside the signature check.
- Add product images: the demo catalogue uses placeholder image URLs; upload real
  ones by extending `Product.image_url` or switching to an `ImageField`.
