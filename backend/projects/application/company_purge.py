from organizations.application.resource_access import delete_scoped_resources_for_purge
from projects.models import MapNodePosition, Project


def purge_company_projects(*, organization_id) -> None:
    for model in (MapNodePosition, Project):
        delete_scoped_resources_for_purge(
            resources=model.objects.filter(organization_id=organization_id),
            organization_id=organization_id,
        )
