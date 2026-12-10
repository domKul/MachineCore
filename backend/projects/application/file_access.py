from dataclasses import dataclass
from uuid import UUID

from organizations.application.access import OrganizationContext
from projects.application.authorization import can_edit_project_content
from projects.models import Folder, Task


@dataclass(frozen=True)
class FolderResourceScope:
    organization_id: int
    project_id: UUID
    folder_id: UUID
    is_archived: bool


def folder_resource_scope(
    *, context: OrganizationContext, folder_id, write: bool = False
) -> FolderResourceScope | None:
    folder = (
        Folder.objects.select_related("project")
        .filter(
            id=folder_id,
            organization=context.organization,
            project__organization=context.organization,
        )
        .first()
    )
    if folder is None:
        return None
    if write and (
        folder.is_archived
        or folder.project.is_archived
        or not can_edit_project_content(context=context, project=folder.project)
    ):
        return None
    return FolderResourceScope(
        organization_id=folder.organization_id,
        project_id=folder.project_id,
        folder_id=folder.id,
        is_archived=folder.is_archived or folder.project.is_archived,
    )


def task_is_in_folder(*, organization_id, project_id, folder_id, task_id) -> bool:
    return Task.objects.filter(
        id=task_id,
        organization_id=organization_id,
        project_id=project_id,
        folder_id=folder_id,
    ).exists()
