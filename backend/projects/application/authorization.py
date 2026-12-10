from django.core.exceptions import PermissionDenied

from organizations.application.access import OrganizationContext
from projects.models import Project, ProjectMembership

ROLE_OWNER = "owner"
ROLE_ADMIN = "admin"
ROLE_PROJECT_MANAGER = "project_manager"
ROLE_EDITOR = "editor"
ROLE_OBSERVER = "observer"
COMPANY_ROLES = {ROLE_OWNER, ROLE_ADMIN}
PROJECT_ROLES = {ROLE_PROJECT_MANAGER, ROLE_EDITOR}


def project_membership_for(*, project: Project, user_id) -> ProjectMembership | None:
    return ProjectMembership.objects.filter(
        project=project, organization=project.organization, user_id=user_id, is_active=True
    ).first()


def can_manage_project(*, context: OrganizationContext, project: Project) -> bool:
    if context.membership.role in COMPANY_ROLES:
        return True
    return (
        context.membership.role == ROLE_PROJECT_MANAGER
        and project_membership_for(project=project, user_id=context.membership.user_id) is not None
    )


def can_edit_project_content(*, context: OrganizationContext, project: Project) -> bool:
    if context.membership.role in COMPANY_ROLES:
        return True
    if context.membership.role not in PROJECT_ROLES:
        return False
    return project_membership_for(project=project, user_id=context.membership.user_id) is not None


def require_project_manager(*, context: OrganizationContext, project: Project) -> None:
    if not can_manage_project(context=context, project=project):
        raise PermissionDenied("Przypisz się do projektu lub poproś właściciela o dostęp.")
    if project.is_archived:
        raise PermissionDenied("Zarchiwizowany projekt jest tylko do odczytu.")


def require_project_editor(*, context: OrganizationContext, project: Project) -> None:
    if not can_edit_project_content(context=context, project=project):
        raise PermissionDenied("Nie masz uprawnień do edycji zawartości tego projektu.")
    if project.is_archived:
        raise PermissionDenied("Zarchiwizowany projekt jest tylko do odczytu.")
