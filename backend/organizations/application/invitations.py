import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from organizations.application.access import OrganizationContext, require_company_admin
from organizations.application.audit import record_event
from organizations.models import (
    EmailVerificationToken,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)
from users.application.notifications import send_styled_email
from users.models import User

UserModel = get_user_model()


def _issue_token() -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    return raw_token, token_hash


def _send_email(
    *, subject: str, title: str, intro: str, action_url: str,
    action_label: str, detail: str, recipient: str
) -> None:
    try:
        send_styled_email(
            subject=subject,
            recipient=recipient,
            context={
                "title": title, "intro": intro, "action_url": action_url,
                "action_label": action_label, "detail": detail, "created": True,
            },
        )
    except Exception as error:
        raise RuntimeError("Nie udało się wysłać wiadomości.") from error


@transaction.atomic
def create_invitation(
    *, organization: Organization, actor: User, email: str, role: str
) -> OrganizationInvitation:
    actor_membership = OrganizationMembership.objects.filter(
        organization=organization, user=actor, is_active=True
    ).first()
    initial_platform_owner_invitation = (
        actor.is_active
        and actor.is_platform_admin
        and role == OrganizationMembership.Role.OWNER
        and not OrganizationMembership.objects.filter(organization=organization).exists()
    )
    if actor_membership is None and not actor.is_platform_admin:
        raise PermissionDenied("Brak dostępu do tej firmy.")

    normalized_email = UserModel.objects.normalize_email(email)
    if role not in OrganizationMembership.Role.values:
        raise ValidationError({"role": "Wybierz prawidłową rolę."})
    if actor_membership is not None:
        require_company_admin(
            OrganizationContext(organization=organization, membership=actor_membership)
        )
    if (
        not actor.is_platform_admin
        and role == OrganizationMembership.Role.OWNER
        and not initial_platform_owner_invitation
        and actor_membership.role != OrganizationMembership.Role.OWNER
    ):
        raise PermissionDenied(
            "Tylko administrator firmy może zapraszać kolejnych administratorów."
        )

    existing_membership = OrganizationMembership.objects.filter(
        organization=organization, user__email=normalized_email, is_active=True
    ).exists()
    if existing_membership:
        raise ValidationError({"email": "Ten użytkownik jest już członkiem firmy."})
    active_invitation = OrganizationInvitation.objects.filter(
        organization=organization,
        email=normalized_email,
        accepted_at__isnull=True,
        revoked_at__isnull=True,
        claimed_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).exists()
    if active_invitation:
        raise ValidationError({"email": "Na ten adres wysłano już aktywne zaproszenie."})

    raw_token, token_hash = _issue_token()
    invitation = OrganizationInvitation.objects.create(
        organization=organization,
        email=normalized_email,
        role=role,
        token_hash=token_hash,
        expires_at=timezone.now() + timedelta(days=settings.ORGANIZATION_INVITATION_TTL_DAYS),
        created_by=actor,
    )
    accept_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/invitations/accept?token={raw_token}"
    record_event(
        organization=organization,
        actor=actor,
        action="invitation.created",
        target_type="invitation",
        target_id=invitation.id,
        metadata={"role": role},
    )
    transaction.on_commit(
        lambda: _send_email(
            subject=f"Zaproszenie do firmy {organization.name}",
            title="Zaproszenie do MachineCore",
            intro=f"Zaproszono Cię do firmy {organization.name} w MachineCore.",
            action_url=accept_url,
            action_label="Przyjmij zaproszenie",
            detail=f"Zaproszenie jest ważne do {invitation.expires_at:%Y-%m-%d %H:%M UTC}.",
            recipient=normalized_email,
        )
    )
    return invitation


@transaction.atomic
def accept_invitation(
    *,
    token: str,
    actor: User | None,
    password: str | None = None,
    first_name: str = "",
    last_name: str = "",
) -> tuple[OrganizationInvitation, User | None]:
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    try:
        invitation = (
            OrganizationInvitation.objects.select_for_update()
            .select_related("organization")
            .get(token_hash=token_hash)
        )
    except OrganizationInvitation.DoesNotExist as error:
        raise ValidationError("Zaproszenie jest nieprawidłowe lub wygasło.") from error

    if invitation.revoked_at or invitation.accepted_at or invitation.expires_at <= timezone.now():
        raise ValidationError("Zaproszenie jest nieprawidłowe lub wygasło.")
    if invitation.claimed_at:
        raise ValidationError("Zaproszenie zostało już użyte. Sprawdź pocztę.")
    if not invitation.organization.is_active:
        raise ValidationError("Firma nie jest aktywna.")

    user = UserModel.objects.filter(email=invitation.email).first()
    if user is not None and user.is_suspended:
        raise ValidationError("Konto jest wyłączone. Skontaktuj się z administratorem.")
    if user is not None and user.is_active and user.email_verified_at:
        if actor is None or actor.pk != user.pk:
            raise PermissionDenied("Zaloguj się na adres wskazany w zaproszeniu.")
        _activate_membership(invitation=invitation, user=user)
        return invitation, None

    if actor is not None:
        raise PermissionDenied("To zaproszenie należy do innego adresu e-mail.")
    if user is not None:
        if user.is_active or user.check_password(password or "") is False:
            raise ValidationError("Nie można przyjąć zaproszenia dla tego konta.")
    else:
        if not password:
            raise ValidationError({"password": "Ustaw hasło do konta."})
        validate_password(password)
        user = UserModel.objects.create_user(
            email=invitation.email,
            password=password,
            first_name=first_name.strip()[:150],
            last_name=last_name.strip()[:150],
            is_active=False,
        )

    raw_token, token_hash = _issue_token()
    EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).update(
        used_at=timezone.now()
    )
    verification = EmailVerificationToken.objects.create(
        user=user,
        token_hash=token_hash,
        expires_at=timezone.now() + timedelta(hours=settings.EMAIL_VERIFICATION_TTL_HOURS),
    )
    invitation.claimed_by = user
    invitation.claimed_at = timezone.now()
    invitation.save(update_fields=["claimed_by", "claimed_at"])
    record_event(
        organization=invitation.organization,
        actor=user,
        action="invitation.claimed",
        target_type="invitation",
        target_id=invitation.id,
        metadata={"verification_token_id": str(verification.id)},
    )
    verify_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/verify-email?token={raw_token}"
    transaction.on_commit(
        lambda: _send_email(
            subject="Potwierdź adres e-mail w MachineCore",
            title="Potwierdź swój adres e-mail",
            intro=(
                "Potwierdź adres, aby aktywować członkostwo w firmie "
                f"{invitation.organization.name}."
            ),
            action_url=verify_url,
            action_label="Potwierdź adres e-mail",
            detail="Jeśli nie zakładasz konta, zignoruj tę wiadomość.",
            recipient=user.email,
        )
    )
    return invitation, user


@transaction.atomic
def verify_email(*, token: str) -> User:
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    try:
        verification = (
            EmailVerificationToken.objects.select_for_update()
            .select_related("user")
            .get(token_hash=token_hash)
        )
    except EmailVerificationToken.DoesNotExist as error:
        raise ValidationError("Link potwierdzający jest nieprawidłowy lub wygasł.") from error
    if verification.used_at or verification.expires_at <= timezone.now():
        raise ValidationError("Link potwierdzający jest nieprawidłowy lub wygasł.")

    user = UserModel.objects.select_for_update().get(pk=verification.user_id)
    if user.is_suspended:
        raise ValidationError("Konto jest wyłączone. Skontaktuj się z administratorem.")
    invitation = (
        OrganizationInvitation.objects.select_for_update()
        .filter(claimed_by=user, accepted_at__isnull=True)
        .select_related("organization")
        .first()
    )
    if (
        invitation is None
        or invitation.revoked_at
        or invitation.expires_at <= timezone.now()
        or not invitation.organization.is_active
    ):
        raise ValidationError("Zaproszenie jest już niedostępne. Poproś o nowe.")

    now = timezone.now()
    verification.used_at = now
    verification.save(update_fields=["used_at"])
    EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).exclude(
        pk=verification.pk
    ).update(used_at=now)
    user.email_verified_at = now
    user.is_active = True
    user.save(update_fields=["email_verified_at", "is_active"])
    _activate_membership(invitation=invitation, user=user)
    return user


@transaction.atomic
def _activate_membership(*, invitation: OrganizationInvitation, user: User) -> None:
    membership, _created = OrganizationMembership.objects.select_for_update().get_or_create(
        organization=invitation.organization,
        user=user,
        defaults={"role": invitation.role, "invited_by": invitation.created_by, "is_active": True},
    )
    if not membership.is_active:
        membership.role = invitation.role
        membership.is_active = True
        membership.deactivated_at = None
        membership.save(update_fields=["role", "is_active", "deactivated_at", "updated_at"])
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_at"])
    record_event(
        organization=invitation.organization,
        actor=user,
        action="invitation.accepted",
        target_type="invitation",
        target_id=invitation.id,
        metadata={"role": invitation.role},
    )


@transaction.atomic
@transaction.atomic
def revoke_invitation(*, organization: Organization, actor: User, invitation_id) -> None:
    actor_membership = OrganizationMembership.objects.filter(
        organization=organization, user=actor, is_active=True
    ).first()
    if actor_membership is None and not actor.is_platform_admin:
        raise PermissionDenied("Brak dostępu do tej firmy.")
    if actor_membership is not None:
        require_company_admin(
            OrganizationContext(organization=organization, membership=actor_membership)
        )
    try:
        invitation = OrganizationInvitation.objects.select_for_update().get(
            id=invitation_id, organization=organization
        )
    except OrganizationInvitation.DoesNotExist as error:
        raise ValidationError("Nie znaleziono zaproszenia.") from error
    if invitation.accepted_at:
        raise ValidationError("Przyjętego zaproszenia nie można unieważnić.")
    if invitation.revoked_at:
        return
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=["revoked_at"])
    if invitation.claimed_by_id:
        EmailVerificationToken.objects.filter(
            user_id=invitation.claimed_by_id, used_at__isnull=True
        ).update(used_at=timezone.now())
        has_memberships = OrganizationMembership.objects.filter(
            user_id=invitation.claimed_by_id, is_active=True
        ).exists()
        if not has_memberships:
            UserModel.objects.filter(pk=invitation.claimed_by_id).update(is_active=False)
    record_event(
        organization=organization,
        actor=actor,
        action="invitation.revoked",
        target_type="invitation",
        target_id=invitation.id,
    )


@transaction.atomic
def delete_invitation(*, organization: Organization, actor: User, invitation_id) -> None:
    membership = OrganizationMembership.objects.filter(
        organization=organization, user=actor, is_active=True
    ).first()
    if not actor.is_platform_admin:
        if membership is None:
            raise PermissionDenied("Brak dostępu do tej firmy.")
        require_company_admin(OrganizationContext(organization=organization, membership=membership))
    try:
        invitation = OrganizationInvitation.objects.select_for_update().get(
            id=invitation_id, organization=organization
        )
    except OrganizationInvitation.DoesNotExist as error:
        raise ValidationError("Nie znaleziono zaproszenia.") from error
    if not invitation.accepted_at and not invitation.revoked_at:
        revoke_invitation(organization=organization, actor=actor, invitation_id=invitation.id)
    record_event(
        organization=organization,
        actor=actor,
        action="invitation.deleted",
        target_type="invitation",
        target_id=invitation.id,
    )
    invitation.delete()


@transaction.atomic
def resend_invitation(*, organization: Organization, actor: User, invitation_id) -> None:
    actor_membership = OrganizationMembership.objects.filter(
        organization=organization, user=actor, is_active=True
    ).first()
    if actor_membership is None and not actor.is_platform_admin:
        raise PermissionDenied("Brak dostępu do tej firmy.")
    if actor_membership is not None:
        require_company_admin(
            OrganizationContext(organization=organization, membership=actor_membership)
        )
    try:
        invitation = OrganizationInvitation.objects.select_for_update().get(
            id=invitation_id, organization=organization
        )
    except OrganizationInvitation.DoesNotExist as error:
        raise ValidationError("Nie znaleziono zaproszenia.") from error
    if invitation.accepted_at or invitation.claimed_at or invitation.revoked_at:
        raise ValidationError("Tego zaproszenia nie można ponownie wysłać.")
    if invitation.expires_at <= timezone.now():
        raise ValidationError("Zaproszenie wygasło. Utwórz nowe zaproszenie.")
    raw_token, invitation.token_hash = _issue_token()
    invitation.save(update_fields=["token_hash"])
    accept_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/invitations/accept?token={raw_token}"
    transaction.on_commit(
        lambda: _send_email(
            subject=f"Zaproszenie do firmy {organization.name}",
            title="Zaproszenie do MachineCore",
            intro=f"Ponownie zaproszono Cię do firmy {organization.name} w MachineCore.",
            action_url=accept_url,
            action_label="Przyjmij zaproszenie",
            detail=f"Zaproszenie jest ważne do {invitation.expires_at:%Y-%m-%d %H:%M UTC}.",
            recipient=invitation.email,
        )
    )
    record_event(
        organization=organization,
        actor=actor,
        action="invitation.resent",
        target_type="invitation",
        target_id=invitation.id,
    )


@transaction.atomic
def resend_verification(*, email: str) -> None:
    normalized_email = UserModel.objects.normalize_email(email)
    user = UserModel.objects.filter(
        email=normalized_email, is_active=False, email_verified_at__isnull=True
    ).first()
    if user is None:
        return
    invitation = (
        OrganizationInvitation.objects.filter(
            claimed_by=user,
            accepted_at__isnull=True,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
            organization__is_active=True,
        )
        .select_related("organization")
        .first()
    )
    if invitation is None:
        return
    raw_token, token_hash = _issue_token()
    EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).update(
        used_at=timezone.now()
    )
    EmailVerificationToken.objects.create(
        user=user,
        token_hash=token_hash,
        expires_at=timezone.now() + timedelta(hours=settings.EMAIL_VERIFICATION_TTL_HOURS),
    )
    verify_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/verify-email?token={raw_token}"
    transaction.on_commit(
        lambda: _send_email(
            subject="Potwierdź adres e-mail w MachineCore",
            title="Potwierdź swój adres e-mail",
            intro="Potwierdź adres e-mail, aby aktywować konto MachineCore.",
            action_url=verify_url,
            action_label="Potwierdź adres e-mail",
            detail="Jeśli nie zakładasz konta, zignoruj tę wiadomość.",
            recipient=user.email,
        )
    )
