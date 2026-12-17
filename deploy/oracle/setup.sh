#!/usr/bin/env bash
# One-time setup for ShopKart on an Oracle Cloud (Ubuntu) VM.
# Run as the default user (ubuntu / opc), NOT with sudo:
#   bash deploy/oracle/setup.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP_USER="$(id -un)"
REPO_URL="${REPO_URL:-https://github.com/prajapatirohitkumar84-lgtm/ShopKart.git}"

echo "==> App directory: $APP_DIR"
echo "==> Running as:    $APP_USER"

# ---------------------------------------------------------------- 1. packages
sudo apt-get update -y
sudo apt-get install -y python3-venv python3-pip nginx git

# ---------------------------------------------------------------- 2. code
if [ ! -f "$APP_DIR/manage.py" ]; then
  cd "$(dirname "$APP_DIR")"
  git clone "$REPO_URL" "$APP_DIR"
fi
cd "$APP_DIR"

# ---------------------------------------------------------------- 3. venv
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt

# ---------------------------------------------------------------- 4. .env
if [ ! -f .env ]; then
  cp .env.example .env
  cat <<EOF

>>> .env ban gayi hai. Ab isme ye values bhariye, phir script dobara chalaiye:
      DJANGO_DEBUG=False
      DJANGO_SECRET_KEY=$(./.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(50))")
      DJANGO_ALLOWED_HOSTS=aapka-domain.com,www.aapka-domain.com
      DATABASE_URL=postgresql://...   (Neon ya Supabase)
      RAZORPAY_KEY_ID=rzp_live_xxx
      RAZORPAY_KEY_SECRET=xxx
      DJANGO_SUPERUSER_USERNAME=admin
      DJANGO_SUPERUSER_EMAIL=aap@example.com
      DJANGO_SUPERUSER_PASSWORD=koi-strong-password
EOF
  exit 0
fi

# ---------------------------------------------------------------- 5. django
./.venv/bin/python manage.py collectstatic --noinput
./.venv/bin/python manage.py migrate --noinput
./.venv/bin/python manage.py ensure_superuser
./.venv/bin/python manage.py seed_data

# ---------------------------------------------------------------- 6. systemd
sed -e "s|__APP_DIR__|$APP_DIR|g" -e "s|__APP_USER__|$APP_USER|g" \
  deploy/oracle/shopkart.service | sudo tee /etc/systemd/system/shopkart.service > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now shopkart
sudo systemctl restart shopkart

# ---------------------------------------------------------------- 7. nginx
sed -e "s|__APP_DIR__|$APP_DIR|g" \
  deploy/oracle/nginx-shopkart.conf | sudo tee /etc/nginx/sites-available/shopkart > /dev/null
sudo ln -sf /etc/nginx/sites-available/shopkart /etc/nginx/sites-enabled/shopkart
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx

# ---------------------------------------------------------------- 8. firewall
# Oracle Ubuntu images block HTTP/HTTPS in iptables by default.
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT || true
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT || true
if command -v netfilter-persistent >/dev/null 2>&1; then
  sudo netfilter-persistent save || true
fi

cat <<EOF

==> Ho gaya. Ab ye check kariye:
    sudo systemctl status shopkart
    curl -I http://127.0.0.1:8000/        # gunicorn jawab de raha hai?
    curl -I http://localhost/             # nginx se page khul raha hai?

Domain lagane ke baad HTTPS:
    sudo apt-get install -y certbot python3-certbot-nginx
    sudo certbot --nginx -d aapka-domain.com -d www.aapka-domain.com

Oracle console me bhi Security List / NSG me port 80 aur 443 khule hone chahiye.
EOF
