import logging

from django.core.exceptions import PermissionDenied
from django.db import transaction

from catalog_costs.application.company_purge import purge_project_catalog
from files_notes.application.company_purge import purge_project_files
from files_notes.storage import delete_stored_file
from organizations.application.audit import record_event
from organizations.application.resource_access import lock_active_organization_for_resource_write
from projects.application.authorization import COMPANY_ROLES
from projects.application.company_purge import purge_project_workspace
from projects.application.workspace import set_project_archived
from projects.models import Project, ProjectPurgeRecord

logger = logging.getLogger(__name__)


def clear_purged_project_storage(*, record_id) -> None:
    record = ProjectPurgeRecord.objects.get(pk=record_id)
    if record.storage_cleared:
        return
    try:
        for key in record.storage_keys:
            delete_stored_file(organization_id=record.organization_id, storage_key=key)
        ProjectPurgeRecord.objects.filter(pk=record_id).update(
            storage_cleared=True, storage_keys=[]
        )
    except (OSError, ValueError):
        logger.exception("Project storage cleanup failed for %s", record.project_id)


@transaction.atomic
def change_project_lifecycle(*, context, project_ids, action, confirmation="") -> None:
    if action == "delete" and (
        context.membership.role not in COMPANY_ROLES or confirmation != "USUŃ"
    ):
        raise PermissionDenied(
            "Trwałe usunięcie wymaga uprawnień administratora firmy i potwierdzenia."
        )
    lock_active_organization_for_resource_write(organization_id=context.organization.id)
    projects = list(
        Project.objects.select_for_update()
        .filter(organization=context.organization, id__in=project_ids)
        .order_by("id")
    )
    if len(projects) != len(project_ids):
        raise PermissionDenied("Nie znaleziono wszystkich projektów w tej firmie.")
    for project in projects:
        if action != "delete":
            set_project_archived(context=context, project=project, archived=action == "archive")
            continue
        keys = purge_project_files(organization_id=context.organization.id, project_id=project.id)
        purge_project_catalog(organization_id=context.organization.id, project_id=project.id)
        purge_project_workspace(organization_id=context.organization.id, project_id=project.id)
        record = ProjectPurgeRecord.objects.create(
            organization_id=context.organization.id,
            project_id=project.id,
            actor=context.membership.user,
            storage_keys=keys,
            storage_cleared=not keys,
        )
        record_event(
            organization=context.organization,
            actor=context.membership.user,
            action="project.deleted",
            target_type="project",
            target_id=project.id,
        )
        if keys:
            transaction.on_commit(
                lambda record_id=record.pk: clear_purged_project_storage(record_id=record_id),
                robust=True,
            )
