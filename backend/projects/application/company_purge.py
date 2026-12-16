from organizations.application.resource_access import delete_scoped_resources_for_purge
from projects.models import MapNodePosition, Project


def purge_company_projects(*, organization_id) -> None:
    for model in (MapNodePosition, Project):
        delete_scoped_resources_for_purge(
            resources=model.objects.filter(organization_id=organization_id),
            organization_id=organization_id,
        )


def purge_project_workspace(*, organization_id, project_id) -> None:
    for model in (MapNodePosition, Project):
        resources = model.objects.filter(organization_id=organization_id)
        resources = (
            resources.filter(pk=project_id)
            if model is Project
            else resources.filter(project_id=project_id)
        )
        delete_scoped_resources_for_purge(
            resources=resources, organization_id=organization_id, project_id=project_id
        )
