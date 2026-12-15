#!/usr/bin/env bash
# Build script used by Render (and any other PaaS that runs a build step).
set -o errexit

pip install -r requirements.txt

python manage.py collectstatic --noinput

# Every deploy runs migrations; they are safe to repeat.
python manage.py migrate --noinput

# Optional: create the admin user on the first deploy if the env vars are set.
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  python manage.py createsuperuser --noinput || echo "Superuser already exists, skipping."
fi

# Demo catalogue: only fills in products that are missing, so your real
# products added later are never overwritten.
python manage.py seed_data
