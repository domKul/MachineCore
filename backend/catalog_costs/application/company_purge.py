from catalog_costs.models import Component, FolderComponent, PriceHistory
from organizations.application.resource_access import delete_scoped_resources_for_purge


def purge_company_catalog(*, organization_id) -> None:
    for model in (PriceHistory, FolderComponent, Component):
        delete_scoped_resources_for_purge(
            resources=model.objects.filter(organization_id=organization_id),
            organization_id=organization_id,
        )


def purge_project_catalog(*, organization_id, project_id) -> None:
    delete_scoped_resources_for_purge(
        resources=PriceHistory.objects.filter(
            organization_id=organization_id, folder_component__project_id=project_id
        ),
        organization_id=organization_id,
    )
    delete_scoped_resources_for_purge(
        resources=FolderComponent.objects.filter(
            organization_id=organization_id, project_id=project_id
        ),
        organization_id=organization_id,
        project_id=project_id,
    )
