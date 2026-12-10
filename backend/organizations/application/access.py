from dataclasses import dataclass
from types import SimpleNamespace

from django.core.exceptions import PermissionDenied

from organizations.models import Organization, OrganizationMembership
from users.models import User


@dataclass(frozen=True)
class OrganizationContext:
    organization: Organization
    membership: OrganizationMembership


def membership_for(user: User, organization_id):
    if user.is_platform_admin:
        organization = Organization.objects.filter(pk=organization_id, is_active=True).first()
        if organization is not None:
            return SimpleNamespace(
                id=None,
                organization=organization,
                organization_id=organization.id,
                user=user,
                user_id=user.pk,
                role=OrganizationMembership.Role.ADMIN,
                is_active=True,
            )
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
    if context.membership.user.is_platform_admin:
        return
    if context.membership.role not in {
        OrganizationMembership.Role.OWNER,
        OrganizationMembership.Role.ADMIN,
    }:
        raise PermissionDenied("Tylko właściciel lub administrator firmy może wykonać tę operację.")
