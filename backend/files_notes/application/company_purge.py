from files_notes.models import FileAsset, Link, Note
from organizations.application.resource_access import delete_scoped_resources_for_purge


def purge_company_files(*, organization_id) -> None:
    for model in (FileAsset, Note, Link):
        delete_scoped_resources_for_purge(
            resources=model.objects.filter(organization_id=organization_id),
            organization_id=organization_id,
        )


def purge_project_files(*, organization_id, project_id) -> list[str]:
    from django.core.exceptions import PermissionDenied
    from django.db.models import Q

    from files_notes.models import FileAttachment

    attachments = FileAttachment.objects.filter(
        Q(task__project_id=project_id) | Q(file_asset__project_id=project_id)
    )
    if attachments.exclude(task__project_id=project_id, file_asset__project_id=project_id).exists():
        raise PermissionDenied("Wykryto załącznik innego projektu.")
    keys = list(
        FileAsset.objects.filter(
            organization_id=organization_id, project_id=project_id
        ).values_list("storage_key", flat=True)
    )
    for model in (FileAsset, Note, Link):
        delete_scoped_resources_for_purge(
            resources=model.objects.filter(organization_id=organization_id, project_id=project_id),
            organization_id=organization_id,
            project_id=project_id,
        )
    return keys
