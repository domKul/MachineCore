import secrets

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from organizations.application.audit import record_event
from organizations.models import Organization, OrganizationMembership
from users.models import User


@transaction.atomic
def create_company_user(
    *, organization: Organization, actor: User, email: str, role: str, password: str | None = None
) -> OrganizationMembership:
    if not actor.is_platform_admin:
        raise PermissionDenied("Brak uprawnień do tworzenia kont użytkowników.")
    if role not in OrganizationMembership.Role.values:
        raise ValidationError({"role": "Nieprawidłowa rola firmy."})
    normalized_email = User.objects.normalize_email(email)
    if User.objects.filter(email=normalized_email).exists():
        raise ValidationError({"email": "Konto z tym adresem e-mail już istnieje."})
    if settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
        raise ValidationError("Skonfiguruj SMTP, aby wysłać dane nowego konta.")
    password = password or secrets.token_urlsafe(24)
    user = User(
        email=normalized_email,
        is_active=True,
        email_verified_at=timezone.now(),
        must_change_password=True,
    )
    validate_password(password, user)
    user.set_password(password)
    user.save()
    membership = OrganizationMembership.objects.create(
        organization=organization,
        user=user,
        role=role,
        invited_by=actor,
    )
    record_event(
        organization=organization,
        actor=actor,
        action="user.provisioned",
        target_type="membership",
        target_id=membership.id,
        metadata={"role": role},
    )
    login_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/login"
    try:
        sent = send_mail(
            subject="Twoje konto w MachineCore",
            message=(
                f"Utworzono konto w firmie {organization.name} w MachineCore.\n\n"
                f"Link do logowania: {login_url}\n"
                f"Adres e-mail: {normalized_email}\n"
                f"Hasło tymczasowe: {password}\n\n"
                "Po pierwszym zalogowaniu ustaw własne hasło."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[normalized_email],
            fail_silently=False,
        )
    except Exception as error:
        raise ValidationError(
            "Nie udało się wysłać wiadomości. Sprawdź konfigurację SMTP i spróbuj ponownie."
        ) from error
    if sent != 1:
        raise ValidationError("Nie udało się wysłać wiadomości. Sprawdź konfigurację SMTP.")
    return membership
