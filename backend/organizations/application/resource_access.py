from django.core.exceptions import PermissionDenied
from django.db import DEFAULT_DB_ALIAS
from django.db.models.deletion import Collector

from organizations.models import Organization


def lock_active_organization_for_resource_write(*, organization_id: int) -> None:
    try:
        Organization.objects.select_for_update().only("id").get(
            id=organization_id,
            is_active=True,
        )
    except Organization.DoesNotExist as error:
        raise PermissionDenied("Firma jest nieaktywna.") from error


def delete_scoped_resources_for_purge(*, resources, organization_id, project_id=None) -> None:
    """Delete a purge batch only if every cascade belongs to the selected company."""
    collector = Collector(using=DEFAULT_DB_ALIAS)
    collector.collect(resources)
    for model, objects in collector.data.items():
        if model is Organization:
            if any(obj.pk != organization_id for obj in objects):
                raise PermissionDenied("Wykryto dane innej firmy.")
        elif not any(field.name == "organization" for field in model._meta.fields) or any(
            obj.organization_id != organization_id for obj in objects
        ):
            raise PermissionDenied("Wykryto dane spoza firmy.")
        if project_id is not None:
            if model.__name__ == "Project" and any(obj.pk != project_id for obj in objects):
                raise PermissionDenied("Wykryto dane innego projektu.")
            if any(field.name == "project" for field in model._meta.fields) and any(
                obj.project_id != project_id for obj in objects
            ):
                raise PermissionDenied("Wykryto dane innego projektu.")
    for queryset in collector.fast_deletes:
        if not any(field.name == "organization" for field in queryset.model._meta.fields):
            raise PermissionDenied("Wykryto dane spoza firmy.")
        if queryset.exclude(organization_id=organization_id).exists():
            raise PermissionDenied("Wykryto dane innej firmy.")
        if (
            project_id is not None
            and any(field.name == "project" for field in queryset.model._meta.fields)
            and queryset.exclude(project_id=project_id).exists()
        ):
            raise PermissionDenied("Wykryto dane innego projektu.")
    collector.delete()
