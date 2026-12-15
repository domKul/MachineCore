from dataclasses import dataclass

from organizations.models import OrganizationMembership


@dataclass(frozen=True)
class ProjectMemberOption:
    user_id: int
    email: str
    name: str
    role: str


def active_project_member(*, organization_id, user_id) -> ProjectMemberOption | None:
    membership = (
        OrganizationMembership.objects.select_for_update().select_related("user")
        .filter(
            organization_id=organization_id,
            user_id=user_id,
            is_active=True,
            organization__is_active=True,
            user__is_active=True,
            role__in=[
                OrganizationMembership.Role.PROJECT_MANAGER,
                OrganizationMembership.Role.EDITOR,
            ],
        )
        .first()
    )
    if membership is None:
        return None
    return ProjectMemberOption(
        user_id=membership.user_id,
        email=membership.user.email,
        name=membership.user.get_full_name() or membership.user.email,
        role=membership.role,
    )


def list_project_member_options(
    *, organization_id, exclude_user_ids=()
) -> list[ProjectMemberOption]:
    memberships = (
        OrganizationMembership.objects.select_related("user")
        .filter(
            organization_id=organization_id,
            is_active=True,
            organization__is_active=True,
            user__is_active=True,
            role__in=[
                OrganizationMembership.Role.PROJECT_MANAGER,
                OrganizationMembership.Role.EDITOR,
            ],
        )
        .exclude(user_id__in=exclude_user_ids)
        .order_by("user__email")
    )
    return [
        ProjectMemberOption(
            user_id=membership.user_id,
            email=membership.user.email,
            name=membership.user.get_full_name() or membership.user.email,
            role=membership.role,
        )
        for membership in memberships
    ]


def project_member_roles(*, organization_id, user_ids) -> dict[int, str]:
    if not user_ids:
        return {}
    return dict(
        OrganizationMembership.objects.filter(
            organization_id=organization_id,
            user_id__in=user_ids,
            is_active=True,
            organization__is_active=True,
            user__is_active=True,
        ).values_list("user_id", "role")
    )
