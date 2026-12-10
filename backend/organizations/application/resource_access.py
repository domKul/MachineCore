from django.core.exceptions import PermissionDenied

from organizations.models import Organization


def lock_active_organization_for_resource_write(*, organization_id: int) -> None:
    try:
        Organization.objects.select_for_update().only("id").get(
            id=organization_id,
            is_active=True,
        )
    except Organization.DoesNotExist as error:
        raise PermissionDenied("Firma jest nieaktywna.") from error
