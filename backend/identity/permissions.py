from rest_framework.permissions import BasePermission

from identity.models import OrganizationRole


class IsPlatformAdministrator(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class HasActiveOrganizationRole(BasePermission):
    """Require the path organization to match the verified session context."""

    def has_permission(self, request, view):
        membership = getattr(request, "active_membership", None)
        organization = getattr(request, "active_organization", None)
        path_org_id = view.kwargs.get("organization_id")
        if membership is None or organization is None:
            return False
        if path_org_id and str(organization.pk) != str(path_org_id):
            return False
        allowed = getattr(view, "required_organization_roles", None)
        return allowed is None or membership.role in allowed


MANAGE_ORGANIZATION_ROLES = (OrganizationRole.OWNER, OrganizationRole.ADMIN)
