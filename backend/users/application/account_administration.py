from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from organizations.models import (
    EmailVerificationToken,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)
from projects.models import ProjectMembership
from users.application.notifications import NotificationError, send_account_notification
from users.models import AccountAdministrationEvent

User = get_user_model()


def require_platform_admin(actor):
    if not actor.is_authenticated or not actor.is_platform_admin:
        raise PermissionDenied("Brak uprawnień administratora platformy.")


def _lock_accounts():
    # Serialize account administration, including checks for the last administrator.
    return list(User.objects.select_for_update().order_by("pk").values_list("pk", flat=True))


def _protect_owners(target):
    memberships = OrganizationMembership.objects.filter(user=target, is_active=True, role="owner")
    organization_ids = list(memberships.values_list("organization_id", flat=True))
    list(Organization.objects.select_for_update().filter(pk__in=organization_ids).order_by("pk"))
    for organization_id in organization_ids:
        if (
            not OrganizationMembership.objects.filter(
                organization_id=organization_id, role="owner", is_active=True, user__is_active=True
            )
            .exclude(user=target)
            .exists()
        ):
            raise ValidationError("Najpierw wyznacz innego aktywnego administratora każdej firmy.")


def _protect_admin(actor, target, *, active, platform_admin):
    if actor.pk == target.pk and (not active or not platform_admin):
        raise ValidationError("Nie możesz wyłączyć własnego konta ani uprawnień administratora.")
    if target.is_platform_admin and not (active and platform_admin):
        if (
            not User.objects.filter(is_active=True, is_staff=True, is_superuser=True)
            .exclude(pk=target.pk)
            .exists()
        ):
            raise ValidationError("Nie można wyłączyć ostatniego administratora platformy.")


def _invalidate_pending_verification(target):
    now = timezone.now()
    EmailVerificationToken.objects.filter(user=target, used_at__isnull=True).update(used_at=now)
    OrganizationInvitation.objects.filter(
        claimed_by=target, accepted_at__isnull=True, revoked_at__isnull=True
    ).update(revoked_at=now)


@transaction.atomic
def update_account(*, actor, user_id, changes):
    require_platform_admin(actor)
    _lock_accounts()
    require_platform_admin(User.objects.get(pk=actor.pk))
    target = User.objects.get(pk=user_id)
    was_active = target.is_active
    active = changes.get("is_active", target.is_active)
    platform_admin = changes.get("is_platform_admin", target.is_staff and target.is_superuser)
    _protect_admin(actor, target, active=active, platform_admin=platform_admin)
    if "is_active" in changes:
        target.is_suspended = not active
        if not active:
            if target.is_active:
                _protect_owners(target)
            target.session_version += 1
            _invalidate_pending_verification(target)
    if "new_password" in changes:
        if not active:
            raise ValidationError("Najpierw włącz konto, aby wysłać hasło tymczasowe.")
        validate_password(changes["new_password"], target)
        target.set_password(changes["new_password"])
        target.must_change_password = True
        target.session_version += 1
    email_changed = (
        "email" in changes and User.objects.normalize_email(changes["email"]) != target.email
    )
    fields = ["password", "must_change_password"] if "new_password" in changes else []
    if "is_active" in changes:
        fields.append("is_suspended")
    for field in ("first_name", "last_name", "email", "is_active"):
        if field in changes:
            value = changes[field]
            if field == "email":
                value = User.objects.normalize_email(value)
                if User.objects.filter(email__iexact=value).exclude(pk=target.pk).exists():
                    raise ValidationError({"email": "Ten adres e-mail jest już używany."})
                if value != target.email:
                    if not changes.get("confirm_email"):
                        raise ValidationError(
                            {"email": "Potwierdź poprawność nowego adresu e-mail."}
                        )
                    _invalidate_pending_verification(target)
                    target.email_verified_at = timezone.now()
                    target.session_version += 1
                    fields.append("email_verified_at")
            setattr(target, field, value)
            fields.append(field)
    if "is_platform_admin" in changes:
        target.is_staff = platform_admin
        target.is_superuser = platform_admin
        fields.extend(["is_staff", "is_superuser"])
    fields.append("session_version")
    target.save(update_fields=fields)
    notification_sent = None
    if "new_password" in changes:
        try:
            send_account_notification(
                recipient=target.email, kind="reset", password=changes["new_password"]
            )
        except NotificationError as error:
            raise ValidationError(str(error)) from None
        notification_sent = True
    elif was_active and not target.is_active:
        try:
            send_account_notification(recipient=target.email, kind="blocked")
            notification_sent = True
        except NotificationError:
            # A security suspension must remain effective even when SMTP is unavailable.
            notification_sent = False
    AccountAdministrationEvent.objects.create(
        actor=actor,
        target_id=str(target.pk),
        action="account.updated",
        changes={
            key: value
            for key, value in changes.items()
            if key not in {"email", "new_password", "confirm_email"}
        }
        | ({"email_changed": True} if email_changed else {})
        | ({"password_reset": True} if "new_password" in changes else {}),
    )
    return target, notification_sent


@transaction.atomic
def delete_account(*, actor, user_id, confirmation_email):
    require_platform_admin(actor)
    _lock_accounts()
    require_platform_admin(User.objects.get(pk=actor.pk))
    target = User.objects.get(pk=user_id)
    if target.is_staff or target.is_superuser:
        raise ValidationError("Konta administratora nie można trwale usunąć.")
    _protect_admin(actor, target, active=False, platform_admin=False)
    if confirmation_email != target.email:
        raise ValidationError("Wpisz dokładny adres e-mail usuwanego konta.")
    if target.is_active:
        _protect_owners(target)
    now = timezone.now()
    OrganizationInvitation.objects.filter(
        email__iexact=target.email, accepted_at__isnull=True, revoked_at__isnull=True
    ).update(revoked_at=now)
    OrganizationMembership.objects.filter(user=target).delete()
    ProjectMembership.objects.filter(user=target).delete()
    AccountAdministrationEvent.objects.create(
        actor=actor, target_id=str(target.pk), action="account.deleted"
    )
    email = target.email
    target.delete()
    try:
        send_account_notification(recipient=email, kind="deleted")
        return True
    except NotificationError:
        # A mail outage must not prevent an authorized account deletion.
        return False
