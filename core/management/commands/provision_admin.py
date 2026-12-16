import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


def upsert_superuser(username: str, email: str, password: str, *, update_existing: bool = False):
    user_model = get_user_model()
    with transaction.atomic():
        user = (
            user_model.objects.filter(username__iexact=username).first()
            or user_model.objects.filter(email__iexact=email)
            .order_by("-is_superuser", "id")
            .first()
        )
        if user is None:
            user = user_model(
                username=username,
                email=email,
                is_active=True,
                is_staff=True,
                is_superuser=True,
            )
            user.set_password(password)
            user.save()
            return user, "created"

        if not update_existing:
            return user, "unchanged"

        changed = False
        if user.username != username:
            if not user_model.objects.exclude(pk=user.pk).filter(username=username).exists():
                user.username = username
                changed = True
        if user.email != email:
            user.email = email
            changed = True
        for flag in ("is_active", "is_staff", "is_superuser"):
            if not getattr(user, flag):
                setattr(user, flag, True)
                changed = True
        if not user.check_password(password):
            user.set_password(password)
            changed = True
        if changed:
            user.save()
            return user, "updated"
        return user, "unchanged"


class Command(BaseCommand):
    help = "Create or update the superuser from DJANGO_SUPERUSER_* environment variables."

    def add_arguments(self, parser):
        parser.add_argument(
            "--update",
            action="store_true",
            help="Update username, email, superuser flags, and password if an account already exists.",
        )

    def handle(self, *args, **options):
        username = (os.getenv("DJANGO_SUPERUSER_USERNAME") or "").strip()
        email = (os.getenv("DJANGO_SUPERUSER_EMAIL") or "").strip()
        password = os.getenv("DJANGO_SUPERUSER_PASSWORD") or ""

        if not all([username, email, password]):
            raise CommandError("Set all DJANGO_SUPERUSER_* environment variables.")

        update_existing = bool(options["update"]) or (
            os.getenv("DJANGO_SUPERUSER_UPDATE", "").strip().lower() in {"1", "true", "yes", "on"}
        )
        _, outcome = upsert_superuser(
            username,
            email,
            password,
            update_existing=update_existing,
        )
        if outcome == "created":
            self.stdout.write(self.style.SUCCESS(f"Created superuser {username}."))
        elif outcome == "updated":
            self.stdout.write(self.style.SUCCESS(f"Updated superuser {username}."))
        else:
            self.stdout.write(f"Superuser {username} already exists; no changes made.")
