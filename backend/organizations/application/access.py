from dataclasses import dataclass

from django.core.exceptions import PermissionDenied

from organizations.models import Organization, OrganizationMembership
from users.models import User


@dataclass(frozen=True)
class OrganizationContext:
    organization: Organization
    membership: OrganizationMembership


def membership_for(user: User, organization_id) -> OrganizationMembership:
    try:
        membership = OrganizationMembership.objects.select_related("organization").get(
            user=user,
            organization_id=organization_id,
            is_active=True,
            organization__is_active=True,
        )
    except OrganizationMembership.DoesNotExist as error:
        raise PermissionDenied("Brak dostępu do tej firmy.") from error
    return membership


def require_active_context(request) -> OrganizationContext:
    organization_id = request.session.get("active_organization_id")
    if not organization_id:
        raise PermissionDenied("Wybierz aktywną firmę.")
    membership = membership_for(request.user, organization_id)
    return OrganizationContext(organization=membership.organization, membership=membership)


def require_company_admin(context: OrganizationContext) -> None:
    if context.membership.role not in {
        OrganizationMembership.Role.OWNER,
        OrganizationMembership.Role.ADMIN,
    }:
        raise PermissionDenied("Tylko właściciel lub administrator firmy może wykonać tę operację.")
