import secrets

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from organizations.application.audit import record_event
from organizations.models import Organization, OrganizationMembership
from users.application.notifications import NotificationError, send_account_notification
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
    try:
        send_account_notification(
            recipient=normalized_email, kind="created", password=password,
            organization=organization.name,
        )
    except NotificationError as error:
        raise ValidationError(str(error)) from None
    return membership
