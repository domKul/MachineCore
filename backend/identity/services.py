from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from audit.services import record_audit
from identity.models import (
    EmailVerificationToken,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationRole,
)
from identity.tokens import hash_token, issue_token
from organizations.models import Organization

User = get_user_model()
INVITATION_TTL = timedelta(days=7)
EMAIL_VERIFICATION_TTL = timedelta(hours=24)


class IdentityConflict(Exception):
    pass


class InvalidInvitation(Exception):
    pass


class InvitationDeliveryFailed(Exception):
    pass


def can_manage_members(actor_membership: OrganizationMembership) -> bool:
    return actor_membership.role in {OrganizationRole.OWNER, OrganizationRole.ADMIN}


def can_assign_role(actor_membership: OrganizationMembership, role: str) -> bool:
    if actor_membership.role == OrganizationRole.OWNER:
        return True
    return actor_membership.role == OrganizationRole.ADMIN and role not in {
        OrganizationRole.OWNER,
        OrganizationRole.ADMIN,
    }


@transaction.atomic
def create_organization(*, name: str, slug: str, owner: User) -> Organization:
    organization = Organization.objects.create(name=name, slug=slug)
    OrganizationMembership.objects.create(
        organization=organization,
        user=owner,
        role=OrganizationRole.OWNER,
    )
    record_audit(
        action="organization.created",
        actor=owner,
        organization=organization,
        target=organization,
    )
    return organization


@transaction.atomic
def create_invitation(
    *,
    organization: Organization,
    issuer: User,
    issuer_membership: OrganizationMembership,
    email: str,
    role: str,
) -> OrganizationInvitation:
    if not can_manage_members(issuer_membership) or not can_assign_role(issuer_membership, role):
        raise PermissionError("Nie masz uprawnień do nadania tej roli.")

    email = email.strip().lower()
    existing_membership = OrganizationMembership.objects.filter(
        organization=organization,
        user__email=email,
        is_active=True,
    ).exists()
    if existing_membership:
        raise IdentityConflict("Ten adres e-mail ma już aktywne członkostwo.")

    now = timezone.now()
    OrganizationInvitation.objects.filter(
        organization=organization,
        email=email,
        accepted_at__isnull=True,
        revoked_at__isnull=True,
    ).update(revoked_at=now)

    raw_token, token_hash = issue_token()
    invitation = OrganizationInvitation.objects.create(
        organization=organization,
        email=email,
        role=role,
        token_hash=token_hash,
        created_by=issuer,
        expires_at=now + INVITATION_TTL,
    )
    invitation_url = f"{settings.FRONTEND_BASE_URL}/invite/accept?token={raw_token}"
    try:
        sent = send_mail(
            subject=f"Zaproszenie do {organization.name} w MachineCore",
            message=(
                f"Zaproszono Cię do organizacji {organization.name} w MachineCore. "
                f"Zaproszenie jest ważne przez 7 dni. Zaakceptuj je: {invitation_url}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
    except Exception as exc:
        raise InvitationDeliveryFailed from exc
    if sent != 1:
        raise InvitationDeliveryFailed

    record_audit(
        action="organization.invitation.created",
        actor=issuer,
        organization=organization,
        target=invitation,
        metadata={"email": email, "role": role},
    )
    return invitation


@transaction.atomic
def accept_invitation(*, token: str, password: str | None, user=None):
    invitation = (
        OrganizationInvitation.objects.select_for_update()
        .select_related("organization")
        .filter(token_hash=hash_token(token))
        .first()
    )
    now = timezone.now()
    if (
        invitation is None
        or invitation.revoked_at is not None
        or invitation.accepted_at is not None
        or invitation.expires_at <= now
        or not invitation.organization.is_active
    ):
        raise InvalidInvitation

    if user is None:
        user = User.objects.filter(email=invitation.email).first()
        if user is not None:
            raise IdentityConflict(
                "To konto już istnieje. Zaloguj się, aby zaakceptować zaproszenie."
            )
        if not password:
            raise ValidationError({"password": "Hasło jest wymagane."})
        candidate = User(email=invitation.email)
        password_validation.validate_password(password, candidate)
        user = User.objects.create_user(email=invitation.email, password=password)
        user.email_verified_at = now
        user.save(update_fields=["email_verified_at"])
    elif user.email.lower() != invitation.email.lower():
        raise InvalidInvitation

    if not user.is_active:
        raise InvalidInvitation

    membership, _ = OrganizationMembership.objects.get_or_create(
        organization=invitation.organization,
        user=user,
        defaults={"role": invitation.role},
    )
    if not membership.is_active:
        membership.role = invitation.role
        membership.is_active = True
        membership.deactivated_at = None
        membership.save(update_fields=["role", "is_active", "deactivated_at"])
    invitation.accepted_at = now
    invitation.accepted_by = user
    invitation.save(update_fields=["accepted_at", "accepted_by"])
    record_audit(
        action="organization.invitation.accepted",
        actor=user,
        organization=invitation.organization,
        target=invitation,
    )
    return user, membership


@transaction.atomic
def update_membership(
    *,
    actor: User,
    actor_membership: OrganizationMembership,
    target: OrganizationMembership,
    role: str | None = None,
    is_active: bool | None = None,
) -> OrganizationMembership:
    target = (
        OrganizationMembership.objects.select_for_update()
        .select_related("organization", "user")
        .get(pk=target.pk)
    )
    actor_membership = OrganizationMembership.objects.select_for_update().get(
        pk=actor_membership.pk
    )
    if target.organization_id != actor_membership.organization_id:
        raise PermissionError("Członkostwo należy do innej organizacji.")
    if not can_manage_members(actor_membership):
        raise PermissionError("Brak uprawnień do zarządzania członkostwami.")

    if role and not can_assign_role(actor_membership, role):
        raise PermissionError("Nie możesz nadać tej roli.")
    if (
        target.role in {OrganizationRole.OWNER, OrganizationRole.ADMIN}
        and actor_membership.role != OrganizationRole.OWNER
    ):
        if role and role != target.role:
            raise PermissionError(
                "Tylko właściciel może zmienić rolę administratora lub właściciela."
            )
        if is_active is False and target.is_active:
            raise PermissionError(
                "Tylko właściciel może dezaktywować administratora lub właściciela."
            )

    if target.role == OrganizationRole.OWNER and (
        role != OrganizationRole.OWNER or is_active is False
    ):
        remaining_owners = OrganizationMembership.objects.select_for_update().filter(
            organization=target.organization,
            role=OrganizationRole.OWNER,
            is_active=True,
        )
        if is_active is False or role and role != OrganizationRole.OWNER:
            if remaining_owners.count() <= 1:
                raise IdentityConflict(
                    "Organizacja musi mieć co najmniej jednego aktywnego właściciela."
                )

    changed = []
    if role and target.role != role:
        target.role = role
        changed.append("role")
    if is_active is not None and target.is_active != is_active:
        target.is_active = is_active
        target.deactivated_at = None if is_active else timezone.now()
        changed.extend(["is_active", "deactivated_at"])
    if changed:
        target.save(update_fields=changed)
        record_audit(
            action="organization.membership.updated",
            actor=actor,
            organization=target.organization,
            target=target,
            metadata={"fields": changed, "role": target.role, "is_active": target.is_active},
        )
    return target


@transaction.atomic
def create_email_verification(*, user: User):
    raw_token, token_hash = issue_token()
    expires_at = timezone.now() + EMAIL_VERIFICATION_TTL
    EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).update(
        used_at=timezone.now()
    )
    token = EmailVerificationToken.objects.create(
        user=user,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    url = f"{settings.FRONTEND_BASE_URL}/email-verification?token={raw_token}"
    sent = send_mail(
        subject="Potwierdź adres e-mail w MachineCore",
        message=f"Aby potwierdzić adres e-mail, otwórz: {url}",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
    if sent != 1:
        raise InvitationDeliveryFailed
    return token
