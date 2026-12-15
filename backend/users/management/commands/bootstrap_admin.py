import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from users.models import User


class Command(BaseCommand):
    help = "Create the first MachineCore platform administrator from environment secrets."

    @transaction.atomic
    def handle(self, *args, **options):
        email = User.objects.normalize_email(os.getenv("MACHINECORE_ADMIN_EMAIL", ""))
        password = os.getenv("MACHINECORE_ADMIN_PASSWORD", "")
        if not email or not password:
            raise CommandError(
                "Ustaw MACHINECORE_ADMIN_EMAIL i MACHINECORE_ADMIN_PASSWORD poza repozytorium."
            )
        if User.objects.filter(is_staff=True, is_superuser=True).exists():
            raise CommandError("Administrator platformy już istnieje; nie utworzono kolejnego.")
        if User.objects.filter(email=email).exists():
            raise CommandError("Konto z tym adresem już istnieje; nie zmieniono jego uprawnień.")
        candidate = User(email=email)
        try:
            validate_password(password, candidate)
        except ValidationError as error:
            raise CommandError(f"Hasło administratora nie spełnia wymagań: {error}") from error
        User.objects.create_superuser(
            email=email,
            password=password,
            must_change_password=True,
        )
        self.stdout.write(self.style.SUCCESS(f"Utworzono administratora platformy: {email}"))
