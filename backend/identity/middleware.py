from identity.models import OrganizationMembership


class OrganizationContextMiddleware:
    """Resolve the session's active organization and revalidate membership per request."""

    session_key = "active_organization_id"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.active_organization = None
        request.active_membership = None
        organization_id = request.session.get(self.session_key)

        if organization_id and request.user.is_authenticated:
            membership = (
                OrganizationMembership.objects.select_related("organization")
                .filter(
                    organization_id=organization_id,
                    user=request.user,
                    is_active=True,
                    organization__is_active=True,
                )
                .first()
            )
            if membership:
                request.active_organization = membership.organization
                request.active_membership = membership
            else:
                request.session.pop(self.session_key, None)
        elif organization_id:
            request.session.pop(self.session_key, None)

        return self.get_response(request)
