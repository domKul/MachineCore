import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.text import slugify

from files_notes.storage import delete_stored_file, store_upload
from organizations.application.audit import record_event
from organizations.application.invitations import create_invitation
from organizations.models import Organization
from users.models import User


@transaction.atomic
def create_organization_for_platform_admin(
    *, actor: User, name: str, owner_email: str = "", logo_upload=None
) -> Organization:
    if not actor.is_platform_admin:
        raise PermissionDenied("Brak uprawnień do utworzenia firmy.")
    normalized_name = name.strip()
    if not normalized_name:
        raise ValidationError({"name": "Podaj nazwę firmy."})
    base_slug = slugify(normalized_name)[:180] or "firma"
    slug = f"{base_slug}-{uuid.uuid4().hex[:8]}"
    organization = Organization.objects.create(name=normalized_name, slug=slug)
    logo_storage_key = None
    try:
        if logo_upload is not None:
            (
                logo_storage_key,
                _size,
                _checksum,
                detected_type,
            ) = store_upload(organization_id=organization.id, upload=logo_upload)
            organization.logo_storage_key = logo_storage_key
            organization.logo_content_type = detected_type
            organization.save(update_fields=["logo_storage_key", "logo_content_type", "updated_at"])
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
            metadata={"logo_added": logo_upload is not None},
        )
    except Exception:
        if logo_storage_key:
            delete_stored_file(organization_id=organization.id, storage_key=logo_storage_key)
        raise
    return organization


@transaction.atomic
def set_organization_active(
    *, actor: User, organization: Organization, is_active: bool
) -> Organization:
    if not actor.is_platform_admin:
        raise PermissionDenied("Brak uprawnień do zarządzania firmami.")
    organization = Organization.objects.select_for_update().get(pk=organization.pk)
    if organization.is_active == is_active:
        return organization
    organization.is_active = is_active
    organization.save(update_fields=["is_active", "updated_at"])
    record_event(
        organization=organization,
        actor=actor,
        action="organization.restored" if is_active else "organization.archived",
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
