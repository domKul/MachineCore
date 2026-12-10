from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from files_notes.models import FileAsset, FileAttachment, Link, Note
from files_notes.storage import delete_stored_file, store_upload
from organizations.application.access import OrganizationContext
from organizations.application.audit import record_event
from organizations.application.resource_access import lock_active_organization_for_resource_write
from projects.application.file_access import folder_resource_scope, task_is_in_folder


def _write_scope(*, context: OrganizationContext, folder_id):
    scope = folder_resource_scope(context=context, folder_id=folder_id, write=True)
    if scope is None:
        raise PermissionDenied("Nie masz uprawnień do edycji tego folderu.")
    return scope


def _write_resource_scope(*, context: OrganizationContext, resource):
    scope = _write_scope(context=context, folder_id=resource.folder_id)
    if resource.organization_id != scope.organization_id or resource.project_id != scope.project_id:
        raise PermissionDenied("Zasób nie należy do tego folderu.")
    return scope


def _clean_filename(value: str) -> str:
    name = value.replace("\\", "/").split("/")[-1]
    name = "".join(character for character in name if character.isprintable()).strip()
    if not name or name in {".", ".."}:
        raise ValidationError({"file": "Podaj prawidłowy plik."})
    if len(name) > 255:
        name = name[:255]
    return name


def _check_quota(*, organization_id: int, incoming_size: int) -> None:
    used = (
        FileAsset.objects.filter(organization_id=organization_id).aggregate(
            total=Sum("size_bytes")
        )["total"]
        or 0
    )
    if used + incoming_size > settings.ORGANIZATION_FILE_QUOTA_BYTES:
        raise ValidationError({"file": "Firma przekroczyłaby skonfigurowany limit przestrzeni."})


@transaction.atomic
def upload_file(*, context: OrganizationContext, folder_id, upload, description="") -> FileAsset:
    scope = _write_scope(context=context, folder_id=folder_id)
    lock_active_organization_for_resource_write(organization_id=scope.organization_id)
    if upload.size > settings.FILE_MAX_UPLOAD_BYTES:
        raise ValidationError({"file": "Plik przekracza skonfigurowany limit przesyłania."})
    _check_quota(organization_id=scope.organization_id, incoming_size=upload.size)
    filename = _clean_filename(upload.name)
    try:
        storage_key, size, checksum, detected_type = store_upload(
            organization_id=scope.organization_id, upload=upload
        )
    except ValueError as error:
        raise ValidationError({"file": str(error)}) from error
    try:
        _check_quota(organization_id=scope.organization_id, incoming_size=size)
        asset = FileAsset.objects.create(
            organization_id=scope.organization_id,
            project_id=scope.project_id,
            folder_id=scope.folder_id,
            storage_key=storage_key,
            original_name=filename,
            description=description.strip(),
            declared_content_type=upload.content_type or "",
            detected_content_type=detected_type,
            size_bytes=size,
            sha256=checksum,
            uploaded_by=context.membership.user,
        )
        record_event(
            organization=context.organization,
            actor=context.membership.user,
            action="file.uploaded",
            target_type="file",
            target_id=asset.id,
            metadata={"folder_id": str(scope.folder_id), "size_bytes": size},
        )
    except Exception:
        delete_stored_file(organization_id=scope.organization_id, storage_key=storage_key)
        raise
    return asset


def list_files(*, context: OrganizationContext, folder_id):
    scope = folder_resource_scope(context=context, folder_id=folder_id)
    if scope is None:
        raise PermissionDenied("Folder nie istnieje w aktywnej firmie.")
    assets = FileAsset.objects.filter(
        organization_id=scope.organization_id,
        project_id=scope.project_id,
        folder_id=scope.folder_id,
        state=FileAsset.State.AVAILABLE,
    ).select_related("uploaded_by")
    return assets.prefetch_related("attachments__task")


def get_file(*, context: OrganizationContext, file_id, write=False) -> FileAsset:
    asset = (
        FileAsset.objects.filter(
            id=file_id,
            organization=context.organization,
            state=FileAsset.State.AVAILABLE,
        )
        .select_related("folder", "project")
        .first()
    )
    if asset is None:
        raise PermissionDenied("Plik nie istnieje w aktywnej firmie.")
    scope = folder_resource_scope(context=context, folder_id=asset.folder_id, write=write)
    if scope is None or scope.project_id != asset.project_id:
        raise PermissionDenied("Nie masz uprawnień do tego pliku.")
    return asset


def record_file_access(*, context: OrganizationContext, asset: FileAsset, preview: bool) -> None:
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="file.previewed" if preview else "file.downloaded",
        target_type="file",
        target_id=asset.id,
        metadata={"folder_id": str(asset.folder_id), "size_bytes": asset.size_bytes},
    )


@transaction.atomic
def update_file(*, context: OrganizationContext, asset: FileAsset, name=None, description=None):
    _write_resource_scope(context=context, resource=asset)
    changes = []
    if name is not None:
        asset.original_name = _clean_filename(name)
        changes.append("original_name")
    if description is not None:
        asset.description = description.strip()
        changes.append("description")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    asset.save(update_fields=[*changes, "updated_at"])
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="file.updated",
        target_type="file",
        target_id=asset.id,
        metadata={"fields": changes},
    )
    return asset


@transaction.atomic
def move_file(*, context: OrganizationContext, asset: FileAsset, destination_folder_id):
    source = _write_resource_scope(context=context, resource=asset)
    destination = _write_scope(context=context, folder_id=destination_folder_id)
    if source.organization_id != destination.organization_id:
        raise ValidationError({"folder_id": "Plik można przenieść tylko w obrębie tej firmy."})
    if asset.attachments.exists():
        raise ValidationError({"file": "Najpierw odłącz plik od zadań, a potem go przenieś."})
    asset.project_id = destination.project_id
    asset.folder_id = destination.folder_id
    asset.save(update_fields=["project", "folder", "updated_at"])
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="file.moved",
        target_type="file",
        target_id=asset.id,
        metadata={
            "from_folder_id": str(source.folder_id),
            "to_folder_id": str(destination.folder_id),
        },
    )
    return asset


@transaction.atomic
def delete_file(*, context: OrganizationContext, asset: FileAsset) -> None:
    _write_resource_scope(context=context, resource=asset)
    asset.attachments.all().delete()
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="file.deleted",
        target_type="file",
        target_id=asset.id,
        metadata={"folder_id": str(asset.folder_id), "size_bytes": asset.size_bytes},
    )
    asset.state = FileAsset.State.DELETED
    asset.deleted_at = timezone.now()
    asset.save(update_fields=["state", "deleted_at", "updated_at"])


@transaction.atomic
def create_note(*, context: OrganizationContext, folder_id, title: str, content: str) -> Note:
    scope = _write_scope(context=context, folder_id=folder_id)
    note = Note.objects.create(
        organization_id=scope.organization_id,
        project_id=scope.project_id,
        folder_id=scope.folder_id,
        title=title.strip(),
        content=content,
        created_by=context.membership.user,
    )
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="note.created",
        target_type="note",
        target_id=note.id,
    )
    return note


def list_notes(*, context: OrganizationContext, folder_id):
    scope = folder_resource_scope(context=context, folder_id=folder_id)
    if scope is None:
        raise PermissionDenied("Folder nie istnieje w aktywnej firmie.")
    return Note.objects.filter(
        organization_id=scope.organization_id,
        folder_id=scope.folder_id,
    ).select_related("created_by")


@transaction.atomic
def update_note(*, context: OrganizationContext, note: Note, title=None, content=None):
    _write_resource_scope(context=context, resource=note)
    changes = []
    if title is not None:
        note.title = title.strip()
        changes.append("title")
    if content is not None:
        note.content = content
        changes.append("content")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    note.save(update_fields=[*changes, "updated_at"])
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="note.updated",
        target_type="note",
        target_id=note.id,
        metadata={"fields": changes},
    )
    return note


@transaction.atomic
def delete_note(*, context: OrganizationContext, note: Note) -> None:
    _write_resource_scope(context=context, resource=note)
    note_id = note.id
    note.delete()
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="note.deleted",
        target_type="note",
        target_id=note_id,
    )


def _validate_web_url(value: str) -> str:
    normalized = value.strip()
    parsed = urlsplit(normalized)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValidationError({"url": "Link musi prowadzić do adresu HTTP lub HTTPS."})
    return normalized


@transaction.atomic
def create_link(*, context: OrganizationContext, folder_id, title: str, description="", url: str):
    scope = _write_scope(context=context, folder_id=folder_id)
    link = Link.objects.create(
        organization_id=scope.organization_id,
        project_id=scope.project_id,
        folder_id=scope.folder_id,
        title=title.strip(),
        description=description.strip(),
        url=_validate_web_url(url),
        created_by=context.membership.user,
    )
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="link.created",
        target_type="link",
        target_id=link.id,
    )
    return link


def list_links(*, context: OrganizationContext, folder_id):
    scope = folder_resource_scope(context=context, folder_id=folder_id)
    if scope is None:
        raise PermissionDenied("Folder nie istnieje w aktywnej firmie.")
    return Link.objects.filter(
        organization_id=scope.organization_id,
        folder_id=scope.folder_id,
    ).select_related("created_by")


@transaction.atomic
def update_link(
    *, context: OrganizationContext, link: Link, title=None, description=None, url=None
):
    _write_resource_scope(context=context, resource=link)
    changes = []
    if title is not None:
        link.title = title.strip()
        changes.append("title")
    if description is not None:
        link.description = description.strip()
        changes.append("description")
    if url is not None:
        link.url = _validate_web_url(url)
        changes.append("url")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    link.save(update_fields=[*changes, "updated_at"])
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="link.updated",
        target_type="link",
        target_id=link.id,
        metadata={"fields": changes},
    )
    return link


@transaction.atomic
def delete_link(*, context: OrganizationContext, link: Link) -> None:
    _write_resource_scope(context=context, resource=link)
    link_id = link.id
    link.delete()
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="link.deleted",
        target_type="link",
        target_id=link_id,
    )


@transaction.atomic
def attach_file_to_task(*, context: OrganizationContext, asset: FileAsset, task_id):
    _write_resource_scope(context=context, resource=asset)
    if not task_is_in_folder(
        organization_id=asset.organization_id,
        project_id=asset.project_id,
        folder_id=asset.folder_id,
        task_id=task_id,
    ):
        raise ValidationError({"task_id": "Wybierz zadanie z tego samego folderu."})
    attachment, _created = FileAttachment.objects.get_or_create(
        organization_id=asset.organization_id,
        file_asset=asset,
        task_id=task_id,
        defaults={"created_by": context.membership.user},
    )
    if _created:
        record_event(
            organization=context.organization,
            actor=context.membership.user,
            action="file.attached_to_task",
            target_type="file",
            target_id=asset.id,
            metadata={"task_id": str(task_id), "folder_id": str(asset.folder_id)},
        )
    return attachment


@transaction.atomic
def detach_file_from_task(*, context: OrganizationContext, asset: FileAsset, task_id):
    _write_resource_scope(context=context, resource=asset)
    deleted, _details = FileAttachment.objects.filter(
        organization_id=asset.organization_id, file_asset=asset, task_id=task_id
    ).delete()
    if deleted:
        record_event(
            organization=context.organization,
            actor=context.membership.user,
            action="file.detached_from_task",
            target_type="file",
            target_id=asset.id,
            metadata={"task_id": str(task_id), "folder_id": str(asset.folder_id)},
        )
