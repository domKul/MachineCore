import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.text import slugify

from organizations.application.audit import record_event
from organizations.application.invitations import create_invitation
from organizations.models import Organization
from users.models import User


@transaction.atomic
def create_organization_for_platform_admin(
    *, actor: User, name: str, owner_email: str = ""
) -> Organization:
    if not actor.is_platform_admin:
        raise PermissionDenied("Brak uprawnień do utworzenia firmy.")
    normalized_name = name.strip()
    if not normalized_name:
        raise ValidationError({"name": "Podaj nazwę firmy."})
    base_slug = slugify(normalized_name)[:180] or "firma"
    slug = f"{base_slug}-{uuid.uuid4().hex[:8]}"
    organization = Organization.objects.create(name=normalized_name, slug=slug)
    if owner_email.strip():
        create_invitation(
            organization=organization,
            actor=actor,
            email=owner_email,
            role="owner",
        )
    record_event(
        organization=organization,
        actor=actor,
        action="organization.created",
        target_type="organization",
        target_id=organization.id,
    )
    return organization


@transaction.atomic
def update_organization(*, organization: Organization, actor: User, changes: dict) -> Organization:
    allowed = {"name", "locale", "timezone", "default_currency"}
    if set(changes) - allowed:
        raise ValidationError("Nie można zmienić przekazanych pól firmy.")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    for field, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
        if not value:
            raise ValidationError({field: "To pole nie może być puste."})
        setattr(organization, field, value)
    organization.full_clean(exclude=["slug"])
    organization.save(update_fields=[*changes.keys(), "updated_at"])
    record_event(
        organization=organization,
        actor=actor,
        action="organization.updated",
        target_type="organization",
        target_id=organization.id,
        metadata={"fields": sorted(changes)},
    )
    return organization
