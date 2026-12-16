import logging

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from catalog_costs.application.company_purge import purge_company_catalog
from files_notes.application.company_purge import purge_company_files
from files_notes.storage import delete_organization_storage
from organizations.application.resource_access import delete_scoped_resources_for_purge
from organizations.models import (
    AuditLog,
    CompanyPurgeRecord,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)
from projects.application.company_purge import purge_company_projects

logger = logging.getLogger(__name__)


def clear_purged_company_storage(*, record_id) -> None:
    record = CompanyPurgeRecord.objects.get(pk=record_id)
    if record.storage_cleared:
        return
    try:
        delete_organization_storage(organization_id=record.organization_id)
        CompanyPurgeRecord.objects.filter(pk=record_id).update(storage_cleared=True)
    except OSError:
        logger.exception("Company storage cleanup failed for %s", record.organization_id)


@transaction.atomic
def permanently_delete_company(*, actor, organization_id, confirmation_name: str) -> None:
    if not actor.is_platform_admin:
        raise PermissionDenied("Brak uprawnień do trwałego usunięcia firmy.")
    organization = Organization.objects.select_for_update().get(pk=organization_id)
    if confirmation_name != organization.name:
        raise ValidationError({"confirmation_name": "Wpisz dokładną nazwę firmy."})
    organization_id = organization.id
    purge_company_files(organization_id=organization_id)
    purge_company_catalog(organization_id=organization_id)
    purge_company_projects(organization_id=organization_id)
    for model in (OrganizationInvitation, OrganizationMembership, AuditLog):
        delete_scoped_resources_for_purge(
            resources=model.objects.filter(organization_id=organization_id),
            organization_id=organization_id,
        )
    delete_scoped_resources_for_purge(
        resources=Organization.objects.filter(pk=organization_id), organization_id=organization_id
    )
    record = CompanyPurgeRecord.objects.create(organization_id=organization_id, actor=actor)
    transaction.on_commit(lambda: clear_purged_company_storage(record_id=record.pk), robust=True)
