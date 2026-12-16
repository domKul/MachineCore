from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from organizations.application.audit import record_event
from organizations.models import Organization, OrganizationMembership
from users.models import User


@transaction.atomic
def update_membership(
    *,
    organization,
    actor: User,
    membership_id,
    role: str | None = None,
    is_active: bool | None = None,
) -> OrganizationMembership:
    Organization.objects.select_for_update().get(pk=organization.pk)
    try:
        target = OrganizationMembership.objects.select_for_update().get(
            id=membership_id, organization=organization
        )
    except OrganizationMembership.DoesNotExist as error:
        raise ValidationError("Nie znaleziono członkostwa.") from error

    actor_membership = OrganizationMembership.objects.filter(
        organization=organization, user=actor, is_active=True
    ).first()
    if not actor.is_platform_admin and (
        actor_membership is None
        or actor_membership.role
        not in {OrganizationMembership.Role.OWNER, OrganizationMembership.Role.ADMIN}
    ):
        raise PermissionDenied("Brak uprawnień do zarządzania członkami firmy.")
    managing_owner = (
        target.role == OrganizationMembership.Role.OWNER
        or role == OrganizationMembership.Role.OWNER
    )
    if (
        not actor.is_platform_admin
        and actor_membership is not None
        and actor_membership.role != OrganizationMembership.Role.OWNER
        and managing_owner
    ):
        raise PermissionDenied("Tylko właściciel może zarządzać rolą właściciela firmy.")

    changes = []
    if role is not None:
        valid_roles = OrganizationMembership.Role.values
        if role not in valid_roles:
            raise ValidationError({"role": "Nieprawidłowa rola."})
        if target.role != role:
            if target.is_active and target.role == OrganizationMembership.Role.OWNER:
                _ensure_another_active_owner(target)
            target.role = role
            changes.append("role")
    if is_active is not None and target.is_active != is_active:
        if not is_active and target.role == OrganizationMembership.Role.OWNER:
            _ensure_another_active_owner(target)
        target.is_active = is_active
        target.deactivated_at = None if is_active else timezone.now()
        changes.extend(["is_active", "deactivated_at"])
    if changes:
        target.save(update_fields=[*changes, "updated_at"])
        record_event(
            organization=organization,
            actor=actor,
            action="membership.updated",
            target_type="membership",
            target_id=target.id,
            metadata={"role": target.role, "is_active": target.is_active},
        )
    return target


def _ensure_another_active_owner(target: OrganizationMembership) -> None:
    other_owner_exists = (
        OrganizationMembership.objects.filter(
            organization=target.organization,
            role=OrganizationMembership.Role.OWNER,
            is_active=True,
            user__is_active=True,
        )
        .exclude(pk=target.pk)
        .exists()
    )
    if not other_owner_exists:
        raise ValidationError("Nie można usunąć ani zdegradować ostatniego właściciela firmy.")
