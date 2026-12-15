"""Create or update the admin user from environment variables.

Runs on every deploy (see build.sh), so the password always matches whatever
DJANGO_SUPERUSER_PASSWORD holds — useful when you forget it or the earlier
createsuperuser run failed.

    DJANGO_SUPERUSER_USERNAME=admin
    DJANGO_SUPERUSER_EMAIL=you@example.com
    DJANGO_SUPERUSER_PASSWORD=StrongPassword123
"""

import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update the superuser using DJANGO_SUPERUSER_* env vars."

    def handle(self, *args, **options):
        username = (os.environ.get("DJANGO_SUPERUSER_USERNAME") or "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD") or ""
        email = (os.environ.get("DJANGO_SUPERUSER_EMAIL") or "").strip()

        if not username or not password:
            self.stdout.write(
                "Skipping superuser: DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD not set."
            )
            return

        user, created = User.objects.get_or_create(
            username=username, defaults={"email": email}
        )
        if email:
            user.email = email
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"Superuser '{username}' {'created' if created else 'updated'} "
                f"(is_superuser={user.is_superuser})."
            )
        )
