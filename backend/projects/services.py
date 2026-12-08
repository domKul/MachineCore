from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from audit.services import record_audit
from identity.models import OrganizationMembership, OrganizationRole
from projects.models import (
    MachineNode,
    MachineNodeKind,
    NodeTemplate,
    Project,
    ProjectMembership,
    ProjectRole,
)

ORGANIZATION_PROJECT_MANAGERS = {
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.PROJECT_MANAGER,
}
MAX_TEMPLATE_NODES = 1000
MAX_TEMPLATE_DEPTH = 128


class ProjectConflict(Exception):
    pass


class InvalidProjectOperation(Exception):
    pass


def is_organization_project_manager(organization_membership) -> bool:
    return bool(
        organization_membership
        and organization_membership.role in ORGANIZATION_PROJECT_MANAGERS
    )


def project_membership_for(*, project: Project, user):
    return ProjectMembership.objects.filter(project=project, user=user, is_active=True).first()


def can_view_project(*, project: Project, organization_membership, user) -> bool:
    return is_organization_project_manager(organization_membership) or bool(
        project_membership_for(project=project, user=user)
    )


def can_edit_project(*, project: Project, organization_membership, user) -> bool:
    if is_organization_project_manager(organization_membership):
        return True
    membership = project_membership_for(project=project, user=user)
    return bool(membership and membership.role == ProjectRole.MANAGER)


def can_edit_structure(*, project: Project, organization_membership, user) -> bool:
    if is_organization_project_manager(organization_membership):
        return True
    membership = project_membership_for(project=project, user=user)
    return bool(membership and membership.role in {ProjectRole.MANAGER, ProjectRole.ENGINEER})


def can_manage_project_members(*, project: Project, organization_membership, user) -> bool:
    if is_organization_project_manager(organization_membership):
        return True
    membership = project_membership_for(project=project, user=user)
    return bool(membership and membership.role == ProjectRole.MANAGER)


@transaction.atomic
def create_project(*, organization, actor, **fields) -> Project:
    project = Project(organization=organization, created_by=actor, **fields)
    project.full_clean(validate_unique=False, validate_constraints=False)
    project.save()
    membership = ProjectMembership(
        project=project, user=actor, role=ProjectRole.MANAGER, is_active=True
    )
    membership.full_clean()
    membership.save()
    record_audit(
        action="project.created",
        actor=actor,
        organization=organization,
        target=project,
        metadata={"code": project.code, "status": project.status},
    )
    return project


@transaction.atomic
def update_project(
    *, project_id, organization, actor, expected_version: int, values: dict
) -> Project:
    project = Project.objects.select_for_update().get(
        pk=project_id, organization=organization, archived_at__isnull=True
    )
    if project.version != expected_version:
        raise ProjectConflict("Projekt został zmieniony. Odśwież dane i spróbuj ponownie.")
    changed = []
    for field, value in values.items():
        if field in {"code", "budget_currency"} and isinstance(value, str):
            value = value.strip().upper()
        if getattr(project, field) != value:
            setattr(project, field, value)
            changed.append(field)
    if not changed:
        return project
    project.version += 1
    project.full_clean(validate_unique=False, validate_constraints=False)
    project.save()
    record_audit(
        action="project.updated",
        actor=actor,
        organization=organization,
        target=project,
        metadata={"changed_fields": changed, "version": project.version},
    )
    return project


@transaction.atomic
def archive_project(*, project_id, organization, actor, expected_version: int) -> Project:
    project = Project.objects.select_for_update().get(
        pk=project_id, organization=organization, archived_at__isnull=True
    )
    if project.version != expected_version:
        raise ProjectConflict("Projekt został zmieniony. Odśwież dane i spróbuj ponownie.")
    project.archived_at = timezone.now()
    project.version += 1
    project.save(update_fields=["archived_at", "version", "updated_at"])
    record_audit(
        action="project.archived",
        actor=actor,
        organization=organization,
        target=project,
        metadata={"version": project.version},
    )
    return project


@transaction.atomic
def assign_project_member(*, project, organization, actor, user_id, role: str):
    _lock_project(project_id=project.pk, organization=organization)
    organization_member = OrganizationMembership.objects.filter(
        organization=organization, user_id=user_id, is_active=True, organization__is_active=True
    ).first()
    if organization_member is None:
        raise InvalidProjectOperation("Użytkownik nie ma aktywnego członkostwa w organizacji.")
    if (
        role == ProjectRole.MANAGER
        and organization_member.role not in ORGANIZATION_PROJECT_MANAGERS
    ):
        raise InvalidProjectOperation(
            "Tylko administrator organizacji może przypisać kierownika projektu."
        )
    membership, created = ProjectMembership.objects.get_or_create(
        project=project,
        user_id=user_id,
        defaults={"role": role, "is_active": True},
    )
    if not created:
        membership.role = role
        membership.is_active = True
    membership.full_clean()
    if created:
        membership.save()
    else:
        membership.save(update_fields=["role", "is_active", "updated_at"])
    record_audit(
        action="project.member.assigned",
        actor=actor,
        organization=organization,
        target=membership,
        metadata={"project_id": str(project.pk), "role": role},
    )
    return membership


@transaction.atomic
def deactivate_project_member(*, membership_id, project, organization, actor):
    _lock_project(project_id=project.pk, organization=organization)
    membership = ProjectMembership.objects.select_for_update().get(
        pk=membership_id, project=project
    )
    if membership.role == ProjectRole.MANAGER and membership.is_active:
        active_managers = ProjectMembership.objects.filter(
            project=project, role=ProjectRole.MANAGER, is_active=True
        ).count()
        if active_managers <= 1:
            raise ProjectConflict("Projekt musi mieć co najmniej jednego aktywnego kierownika.")
    if membership.is_active:
        membership.is_active = False
        membership.save(update_fields=["is_active", "updated_at"])
        record_audit(
            action="project.member.deactivated",
            actor=actor,
            organization=organization,
            target=membership,
            metadata={"project_id": str(project.pk)},
        )
    return membership


def _lock_project(*, project_id, organization):
    project = Project.objects.select_for_update().filter(
        pk=project_id, organization=organization, archived_at__isnull=True
    ).first()
    if project is None:
        raise Project.DoesNotExist
    return project


def _validate_parent(*, project, parent_id):
    if parent_id is None:
        return None
    parent = MachineNode.objects.filter(
        pk=parent_id, project=project, organization=project.organization, is_archived=False
    ).first()
    if parent is None:
        raise InvalidProjectOperation(
            "Element nadrzędny nie należy do aktywnej struktury projektu."
        )
    return parent


@transaction.atomic
def create_machine_node(*, project_id, organization, actor, values: dict) -> MachineNode:
    project = _lock_project(project_id=project_id, organization=organization)
    parent = _validate_parent(project=project, parent_id=values.pop("parent_id", None))
    node = MachineNode(
        organization=organization,
        project=project,
        parent=parent,
        created_by=actor,
        **values,
    )
    node.full_clean()
    node.save()
    record_audit(
        action="machine_node.created",
        actor=actor,
        organization=organization,
        target=node,
        metadata={"project_id": str(project.pk), "kind": node.kind},
    )
    return node


@transaction.atomic
def update_machine_node(*, node_id, project, organization, actor, values: dict) -> MachineNode:
    _lock_project(project_id=project.pk, organization=organization)
    node = MachineNode.objects.select_for_update().get(
        pk=node_id, project=project, organization=organization, is_archived=False
    )
    changed = []
    parent_id = values.pop("parent_id", ...)
    if parent_id is not ...:
        parent = _validate_parent(project=project, parent_id=parent_id)
        if parent and parent.pk == node.pk:
            raise InvalidProjectOperation("Element nie może być swoim rodzicem.")
        ancestor = parent
        while ancestor is not None:
            if ancestor.pk == node.pk:
                raise InvalidProjectOperation("Przeniesienie utworzyłoby cykl w strukturze.")
            ancestor = ancestor.parent
        if node.parent_id != (parent.pk if parent else None):
            node.parent = parent
            changed.append("parent")
    for field, value in values.items():
        if getattr(node, field) != value:
            setattr(node, field, value)
            changed.append(field)
    if not changed:
        return node
    node.full_clean()
    for child in node.children.filter(is_archived=False):
        child.parent = node
        child.full_clean()
    node.save()
    record_audit(
        action="machine_node.updated",
        actor=actor,
        organization=organization,
        target=node,
        metadata={"project_id": str(project.pk), "changed_fields": changed},
    )
    return node


@transaction.atomic
def archive_machine_node(*, node_id, project, organization, actor) -> int:
    _lock_project(project_id=project.pk, organization=organization)
    root = MachineNode.objects.select_for_update().filter(
        pk=node_id, project=project, organization=organization, is_archived=False
    ).first()
    if root is None:
        raise MachineNode.DoesNotExist
    nodes = list(MachineNode.objects.filter(project=project, is_archived=False))
    child_ids: dict[str, list[str]] = {}
    for node in nodes:
        if node.parent_id:
            child_ids.setdefault(str(node.parent_id), []).append(str(node.pk))
    pending = [str(root.pk)]
    subtree = []
    visited = set()
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        subtree.append(current)
        pending.extend(child_ids.get(current, []))
    MachineNode.objects.filter(pk__in=subtree).update(is_archived=True, updated_at=timezone.now())
    record_audit(
        action="machine_node.subtree_archived",
        actor=actor,
        organization=organization,
        target=root,
        metadata={"project_id": str(project.pk), "archived_count": len(subtree)},
    )
    return len(subtree)


def _template_structure(root: MachineNode) -> list[dict]:
    children = list(
        MachineNode.objects.filter(project=root.project, is_archived=False)
        .order_by("sort_order", "name", "id")
        .only("id", "parent_id", "kind", "name", "technical_tag", "quantity", "unit")
    )
    by_parent: dict[str | None, list[MachineNode]] = {}
    for child in children:
        by_parent.setdefault(str(child.parent_id) if child.parent_id else None, []).append(child)
    result: list[dict] = []
    queue: list[tuple[MachineNode, int | None, int]] = [(root, None, 0)]
    while queue:
        node, parent_index, depth = queue.pop(0)
        if depth > MAX_TEMPLATE_DEPTH or len(result) >= MAX_TEMPLATE_NODES:
            raise InvalidProjectOperation("Struktura przekracza limit rozmiaru wzorca.")
        index = len(result)
        result.append(
            {
                "parent_index": parent_index,
                "kind": node.kind,
                "name": node.name,
                "technical_tag": node.technical_tag,
                "quantity": str(node.quantity),
                "unit": node.unit,
                "sort_order": node.sort_order,
            }
        )
        queue.extend((child, index, depth + 1) for child in by_parent.get(str(node.pk), []))
    return result


@transaction.atomic
def create_node_template(*, node_id, project, organization, actor, name: str) -> NodeTemplate:
    _lock_project(project_id=project.pk, organization=organization)
    root = MachineNode.objects.select_for_update().filter(
        pk=node_id, project=project, organization=organization, is_archived=False
    ).first()
    if root is None:
        raise MachineNode.DoesNotExist
    template = NodeTemplate.objects.create(
        organization=organization,
        name=name.strip(),
        structure=_template_structure(root),
        created_by=actor,
    )
    record_audit(
        action="machine_node.template_created",
        actor=actor,
        organization=organization,
        target=template,
        metadata={"project_id": str(project.pk), "node_count": len(template.structure)},
    )
    return template


def _validated_template_rows(template: NodeTemplate) -> list[dict]:
    if not isinstance(template.structure, list) or not template.structure:
        raise InvalidProjectOperation("Wzorzec nie zawiera prawidłowej struktury.")
    if len(template.structure) > MAX_TEMPLATE_NODES:
        raise InvalidProjectOperation("Wzorzec przekracza limit liczby elementów.")
    rows = []
    depths: list[int] = []
    for index, row in enumerate(template.structure):
        if not isinstance(row, dict):
            raise InvalidProjectOperation("Wzorzec ma nieprawidłowy format.")
        parent_index = row.get("parent_index")
        if parent_index is not None and (
            not isinstance(parent_index, int)
            or isinstance(parent_index, bool)
            or parent_index < 0
            or parent_index >= index
        ):
            raise InvalidProjectOperation("Wzorzec zawiera nieprawidłowe powiązanie rodzica.")
        depth = 0 if parent_index is None else depths[parent_index] + 1
        if depth > MAX_TEMPLATE_DEPTH:
            raise InvalidProjectOperation("Wzorzec przekracza limit poziomów zagnieżdżenia.")
        try:
            quantity = Decimal(str(row["quantity"]))
        except (KeyError, InvalidOperation):
            raise InvalidProjectOperation("Wzorzec zawiera nieprawidłową ilość.") from None
        if not quantity.is_finite() or quantity <= 0:
            raise InvalidProjectOperation("Ilość elementu wzorca musi być większa od zera.")
        kind = row.get("kind")
        if kind not in MachineNodeKind.values:
            raise InvalidProjectOperation("Wzorzec zawiera nieznany typ elementu.")
        name = row.get("name")
        tag = row.get("technical_tag", "")
        unit = row.get("unit", "")
        if not isinstance(name, str) or not name.strip() or len(name) > 200:
            raise InvalidProjectOperation("Wzorzec zawiera nieprawidłową nazwę elementu.")
        if (
            not isinstance(tag, str)
            or len(tag) > 100
            or not isinstance(unit, str)
            or len(unit) > 32
        ):
            raise InvalidProjectOperation("Wzorzec zawiera nieprawidłowe oznaczenie lub jednostkę.")
        rows.append(
            {
                "parent_index": parent_index,
                "kind": kind,
                "name": name.strip(),
                "technical_tag": tag,
                "quantity": quantity,
                "unit": unit,
                "sort_order": _template_sort_order(row.get("sort_order", 0)),
            }
        )
        depths.append(depth)
    return rows


def _template_sort_order(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise InvalidProjectOperation("Wzorzec zawiera nieprawidłową kolejność elementu.") from None
    if parsed < 0 or parsed > 2_147_483_647:
        raise InvalidProjectOperation("Wzorzec zawiera nieprawidłową kolejność elementu.")
    return parsed


@transaction.atomic
def apply_node_template(*, template_id, project_id, organization, actor, parent_id=None):
    project = _lock_project(project_id=project_id, organization=organization)
    template = NodeTemplate.objects.filter(id=template_id, organization=organization).first()
    if template is None:
        raise NodeTemplate.DoesNotExist
    root_parent = _validate_parent(project=project, parent_id=parent_id)
    rows = _validated_template_rows(template)
    created: list[MachineNode] = []
    for row in rows:
        parent_index = row.pop("parent_index")
        parent = created[parent_index] if parent_index is not None else root_parent
        node = MachineNode(
            organization=organization,
            project=project,
            parent=parent,
            created_by=actor,
            **row,
        )
        node.full_clean()
        node.save()
        created.append(node)
    record_audit(
        action="machine_node.template_applied",
        actor=actor,
        organization=organization,
        target=template,
        metadata={"project_id": str(project.pk), "created_count": len(created)},
    )
    return created
