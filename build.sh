#!/usr/bin/env bash
# Build script used by Render (and any other PaaS that runs a build step).
set -o errexit

pip install -r requirements.txt

python manage.py collectstatic --noinput

# Every deploy runs migrations; they are safe to repeat.
python manage.py migrate --noinput

# Create or update the admin user from env vars (idempotent, safe on every deploy).
python manage.py ensure_superuser

# Demo catalogue: only fills in products that are missing, so your real
# products added later are never overwritten.
python manage.py seed_data
