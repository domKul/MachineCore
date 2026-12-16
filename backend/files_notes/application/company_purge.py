from files_notes.models import FileAsset, Link, Note
from organizations.application.resource_access import delete_scoped_resources_for_purge


def purge_company_files(*, organization_id) -> None:
    for model in (FileAsset, Note, Link):
        delete_scoped_resources_for_purge(
            resources=model.objects.filter(organization_id=organization_id),
            organization_id=organization_id,
        )
