import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


User = get_user_model()


class Command(BaseCommand):
    help = "Create local demo admin/customer accounts and restaurant sample data."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_demo is available only when DJANGO_DEBUG=1. "
                "Do not use demo data in production."
            )

        admin_email = self.get_email(
            os.environ.get("SEED_ADMIN_EMAIL", "demo-admin@example.test"),
            "SEED_ADMIN_EMAIL",
        )
        customer_email = self.get_email(
            os.environ.get("SEED_CUSTOMER_EMAIL", "testcustomer@example.com"),
            "SEED_CUSTOMER_EMAIL",
        )
        if admin_email == customer_email:
            raise CommandError(
                "SEED_ADMIN_EMAIL and SEED_CUSTOMER_EMAIL must be different."
            )

        admin_password = os.environ.get("SEED_ADMIN_PASSWORD", "")
        customer_password = os.environ.get("SEED_CUSTOMER_PASSWORD", "")
        if not admin_password.strip():
            raise CommandError("Set SEED_ADMIN_PASSWORD for the local demo admin.")
        if not customer_password.strip():
            raise CommandError("Set SEED_CUSTOMER_PASSWORD for the demo customer.")

        admin_created = self.create_admin(admin_email, admin_password)
        call_command("seed_data", stdout=self.stdout)
        call_command("seed_demo_foods", stdout=self.stdout)
        self.stdout.write(
            self.style.SUCCESS(
                "Demo admin " + ("created." if admin_created else "already exists; left unchanged.")
            )
        )

    @staticmethod
    def get_email(value, variable_name):
        email = value.strip()
        if not email:
            raise CommandError(f"{variable_name} cannot be empty.")
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError(f"{variable_name} must be a valid email.") from exc
        return User.objects.normalize_email(email).casefold()

    @staticmethod
    def create_admin(email, password):
        existing = User.objects.filter(email__iexact=email).first()
        if existing:
            if existing.role != User.Role.ADMIN:
                raise CommandError(
                    "SEED_ADMIN_EMAIL belongs to a non-admin account; "
                    "choose another local demo email."
                )
            return False

        User.objects.create_superuser(
            email=email,
            password=password,
            first_name="Demo",
            last_name="Admin",
        )
        return True
