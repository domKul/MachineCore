import math
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models.functions import Lower, Trim
from django.utils import timezone

from organizations.application.access import OrganizationContext
from organizations.application.audit import record_event
from organizations.application.project_access import active_project_member
from projects.application.authorization import (
    COMPANY_ROLES,
    PROJECT_ROLES,
    ROLE_PROJECT_MANAGER,
    can_manage_project,
    require_project_editor,
    require_project_manager,
)
from projects.models import Folder, MapNodePosition, Project, ProjectMembership, Task


def _validated_name(value: str, *, field: str, maximum: int) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValidationError({field: "To pole jest wymagane."})
    if len(normalized) > maximum:
        raise ValidationError({field: f"Wpisz maksymalnie {maximum} znaków."})
    return normalized


def _ensure_unique_folder_name(*, project: Project, name: str, exclude_id=None) -> None:
    matches = Folder.objects.filter(project=project).annotate(
        normalized_name=Lower(Trim("name"))
    ).filter(normalized_name=name.strip().lower())
    if exclude_id is not None:
        matches = matches.exclude(id=exclude_id)
    if matches.exists():
        raise ValidationError({"name": "Teczka o tej nazwie już istnieje w tym projekcie."})


def _radial_position(index: int) -> tuple[float, float]:
    golden_angle = math.pi * (3 - math.sqrt(5))
    radius = 360.0 * math.sqrt(index + 1)
    angle = -math.pi / 2 + golden_angle * index
    return round(radius * math.cos(angle), 2), round(radius * math.sin(angle), 2)


def _create_positions(*, project: Project, actor, folders: list[Folder]) -> None:
    MapNodePosition.objects.create(
        organization=project.organization,
        project=project,
        node_kind=MapNodePosition.NodeKind.PROJECT,
        node_id=project.id,
        x=0,
        y=0,
        updated_by=actor,
    )
    root_index = 0
    child_counts = {}
    for folder in folders:
        if folder.parent_folder_id:
            parent_position = MapNodePosition.objects.get(
                project=project,
                node_kind=MapNodePosition.NodeKind.FOLDER,
                node_id=folder.parent_folder_id,
            )
            sibling_index = child_counts.get(folder.parent_folder_id, 0)
            child_counts[folder.parent_folder_id] = sibling_index + 1
            x, y = parent_position.x + 350, parent_position.y + sibling_index * 220
        else:
            x, y = _radial_position(root_index)
            root_index += 1
        MapNodePosition.objects.create(
            organization=project.organization,
            project=project,
            node_kind=MapNodePosition.NodeKind.FOLDER,
            node_id=folder.id,
            x=x,
            y=y,
            updated_by=actor,
        )


def _add_membership(*, project: Project, user, context: OrganizationContext) -> None:
    if context.membership.role in PROJECT_ROLES:
        ProjectMembership.objects.get_or_create(
            organization=project.organization,
            project=project,
            user=user,
            defaults={"is_active": True},
        )


@transaction.atomic
def create_project_with_folders(
    *, context: OrganizationContext, name: str, description: str = "", folders: list[dict]
) -> Project:
    role = context.membership.role
    if role not in COMPANY_ROLES | {ROLE_PROJECT_MANAGER}:
        raise PermissionDenied(
            "Tylko właściciel, administrator lub kierownik utworzy projekt."
        )
    project = Project.objects.create(
        organization=context.organization,
        name=_validated_name(name, field="name", maximum=200),
        description=description.strip(),
        created_by=context.membership.user,
    )
    created_folders = []
    folders_by_key = {}
    for index, values in enumerate(folders):
        parent_key = values.get("parent_key")
        parent = folders_by_key.get(parent_key) if parent_key is not None else None
        if parent_key is not None and parent is None:
            raise ValidationError({"folders": "Nie znaleziono wcześniejszego folderu nadrzędnego."})
        validated_name = _validated_name(values["name"], field="folders", maximum=200)
        _ensure_unique_folder_name(project=project, name=validated_name)
        folder = Folder.objects.create(
            organization=context.organization,
            project=project,
            parent_folder=parent,
            name=validated_name,
            description=values.get("description", "").strip(),
            color=values.get("color", Folder.Color.BLUE),
            sort_order=index,
            created_by=context.membership.user,
        )
        created_folders.append(folder)
        folders_by_key[values.get("key", index)] = folder
    _add_membership(project=project, user=context.membership.user, context=context)
    _create_positions(project=project, actor=context.membership.user, folders=created_folders)
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="project.created",
        target_type="project",
        target_id=project.id,
        metadata={
            "folder_count": len(created_folders),
            "nested_folder_count": sum(bool(item.parent_folder_id) for item in created_folders),
        },
    )
    return project


@transaction.atomic
def update_project(*, context: OrganizationContext, project: Project, name=None, description=None):
    require_project_manager(context=context, project=project)
    changes = []
    if name is not None:
        project.name = _validated_name(name, field="name", maximum=200)
        changes.append("name")
    if description is not None:
        project.description = description.strip()
        changes.append("description")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    project.save(update_fields=[*changes, "updated_at"])
    record_event(
        organization=project.organization,
        actor=context.membership.user,
        action="project.updated",
        target_type="project",
        target_id=project.id,
        metadata={"fields": changes},
    )
    return project


@transaction.atomic
def set_project_archived(*, context: OrganizationContext, project: Project, archived: bool):
    if context.membership.role not in COMPANY_ROLES and not can_manage_project(
        context=context, project=project
    ):
        raise PermissionDenied("Przypisz się do projektu lub poproś właściciela o dostęp.")
    if project.is_archived == archived:
        return project
    project.is_archived = archived
    project.save(update_fields=["is_archived", "updated_at"])
    record_event(
        organization=project.organization,
        actor=context.membership.user,
        action="project.archived" if archived else "project.restored",
        target_type="project",
        target_id=project.id,
    )
    return project


@transaction.atomic
def create_folder(
    *,
    context: OrganizationContext,
    project: Project,
    name: str,
    description="",
    parent_folder=None,
    color=Folder.Color.BLUE,
):
    require_project_manager(context=context, project=project)
    Project.objects.select_for_update().get(id=project.id)
    if parent_folder is not None and (
        parent_folder.project_id != project.id
        or parent_folder.organization_id != project.organization_id
        or parent_folder.is_archived
    ):
        raise ValidationError({"parent_folder_id": "Wybierz aktywny folder z tego projektu."})
    max_order = (
        Folder.objects.filter(project=project)
        .order_by("-sort_order")
        .values_list("sort_order", flat=True)
        .first()
    )
    validated_name = _validated_name(name, field="name", maximum=200)
    _ensure_unique_folder_name(project=project, name=validated_name)
    folder = Folder.objects.create(
        organization=project.organization,
        project=project,
        parent_folder=parent_folder,
        name=validated_name,
        description=description.strip(),
        color=color,
        sort_order=(max_order + 1) if max_order is not None else 0,
        created_by=context.membership.user,
    )
    if parent_folder:
        parent_position = MapNodePosition.objects.filter(
            project=project,
            node_kind=MapNodePosition.NodeKind.FOLDER,
            node_id=parent_folder.id,
        ).first()
        sibling_index = Folder.objects.filter(
            project=project, parent_folder=parent_folder
        ).exclude(id=folder.id).count()
        x = (parent_position.x if parent_position else 0) + 350
        y = (parent_position.y if parent_position else 0) + sibling_index * 220
    else:
        count = Folder.objects.filter(
            project=project, is_archived=False, parent_folder__isnull=True
        ).exclude(id=folder.id).count()
        x, y = _radial_position(count)
    MapNodePosition.objects.create(
        organization=project.organization,
        project=project,
        node_kind=MapNodePosition.NodeKind.FOLDER,
        node_id=folder.id,
        x=x,
        y=y,
        updated_by=context.membership.user,
    )
    record_event(
        organization=project.organization,
        actor=context.membership.user,
        action="folder.created",
        target_type="folder",
        target_id=folder.id,
    )
    return folder


@transaction.atomic
def update_folder(
    *, context: OrganizationContext, folder: Folder, name=None, description=None, color=None
):
    require_project_manager(context=context, project=folder.project)
    Project.objects.select_for_update().get(id=folder.project_id)
    changes = []
    if name is not None:
        validated_name = _validated_name(name, field="name", maximum=200)
        _ensure_unique_folder_name(
            project=folder.project, name=validated_name, exclude_id=folder.id
        )
        folder.name = validated_name
        changes.append("name")
    if description is not None:
        folder.description = description.strip()
        changes.append("description")
    if color is not None:
        folder.color = color
        changes.append("color")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    folder.save(update_fields=[*changes, "updated_at"])
    record_event(
        organization=folder.organization,
        actor=context.membership.user,
        action="folder.updated",
        target_type="folder",
        target_id=folder.id,
        metadata={"fields": changes},
    )
    return folder


@transaction.atomic
def reorder_folders(*, context: OrganizationContext, project: Project, folder_ids: list) -> None:
    require_project_manager(context=context, project=project)
    folders = list(
        Folder.objects.select_for_update()
        .filter(project=project, is_archived=False)
        .order_by("sort_order", "created_at", "id")
    )
    current_ids = {str(folder.id) for folder in folders}
    requested_ids = [str(folder_id) for folder_id in folder_ids]
    if len(requested_ids) != len(current_ids) or set(requested_ids) != current_ids:
        raise ValidationError(
            {"folder_ids": "Lista musi obejmować wszystkie aktywne foldery."}
        )
    by_id = {str(folder.id): folder for folder in folders}
    ordered = []
    for index, folder_id in enumerate(requested_ids):
        folder = by_id[folder_id]
        folder.sort_order = index
        folder.updated_at = timezone.now()
        ordered.append(folder)
    Folder.objects.bulk_update(ordered, ["sort_order", "updated_at"])
    record_event(
        organization=project.organization,
        actor=context.membership.user,
        action="folder.order_changed",
        target_type="project",
        target_id=project.id,
        metadata={"folder_count": len(ordered)},
    )


@transaction.atomic
def set_folder_archived(*, context: OrganizationContext, folder: Folder, archived: bool):
    require_project_manager(context=context, project=folder.project)
    if folder.is_archived == archived:
        return folder
    descendant_ids = {folder.id}
    frontier = {folder.id}
    while frontier:
        children = set(
            Folder.objects.filter(project=folder.project, parent_folder_id__in=frontier)
            .exclude(id__in=descendant_ids)
            .values_list("id", flat=True)
        )
        descendant_ids.update(children)
        frontier = children
    Folder.objects.filter(id__in=descendant_ids).update(
        is_archived=archived, updated_at=timezone.now()
    )
    folder.refresh_from_db()
    record_event(
        organization=folder.organization,
        actor=context.membership.user,
        action="folder.archived" if archived else "folder.restored",
        target_type="folder",
        target_id=folder.id,
        metadata={"descendant_count": max(0, len(descendant_ids) - 1)},
    )
    return folder


@transaction.atomic
def create_task(
    *, context: OrganizationContext, folder: Folder, title: str, description: str = ""
) -> Task:
    require_project_editor(context=context, project=folder.project)
    if folder.is_archived:
        raise PermissionDenied("Nie można dodawać zadań do zarchiwizowanego folderu.")
    task = Task.objects.create(
        organization=folder.organization,
        project=folder.project,
        folder=folder,
        title=_validated_name(title, field="title", maximum=240),
        description=description.strip(),
        created_by=context.membership.user,
    )
    record_event(
        organization=task.organization,
        actor=context.membership.user,
        action="task.created",
        target_type="task",
        target_id=task.id,
    )
    return task


@transaction.atomic
def update_task(*, context: OrganizationContext, task: Task, title=None, description=None):
    require_project_editor(context=context, project=task.project)
    if task.is_archived or task.folder.is_archived:
        raise PermissionDenied("Zarchiwizowane zadanie jest tylko do odczytu.")
    changes = []
    if title is not None:
        task.title = _validated_name(title, field="title", maximum=240)
        changes.append("title")
    if description is not None:
        task.description = description.strip()
        changes.append("description")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    task.save(update_fields=[*changes, "updated_at"])
    record_event(
        organization=task.organization,
        actor=context.membership.user,
        action="task.updated",
        target_type="task",
        target_id=task.id,
        metadata={"fields": changes},
    )
    return task


@transaction.atomic
def set_task_completed(*, context: OrganizationContext, task: Task, completed: bool) -> Task:
    require_project_editor(context=context, project=task.project)
    if task.is_archived or task.folder.is_archived:
        raise PermissionDenied("Nie można zmienić stanu zarchiwizowanego zadania.")
    if task.is_completed == completed:
        return task
    task.is_completed = completed
    task.save(update_fields=["is_completed", "updated_at"])
    record_event(
        organization=task.organization,
        actor=context.membership.user,
        action="task.completed" if completed else "task.reopened",
        target_type="task",
        target_id=task.id,
    )
    return task


@transaction.atomic
def set_task_archived(*, context: OrganizationContext, task: Task, archived: bool) -> Task:
    require_project_editor(context=context, project=task.project)
    if task.folder.is_archived:
        raise PermissionDenied("Nie można zmienić zadania w zarchiwizowanym folderze.")
    if task.is_archived == archived:
        return task
    task.is_archived = archived
    task.save(update_fields=["is_archived", "updated_at"])
    record_event(
        organization=task.organization,
        actor=context.membership.user,
        action="task.archived" if archived else "task.restored",
        target_type="task",
        target_id=task.id,
    )
    return task


@transaction.atomic
def delete_task(*, context: OrganizationContext, task: Task) -> None:
    require_project_editor(context=context, project=task.project)
    if task.is_archived:
        raise PermissionDenied("Zarchiwizowane zadanie jest tylko do odczytu.")
    record_event(
        organization=task.organization,
        actor=context.membership.user,
        action="task.deleted",
        target_type="task",
        target_id=task.id,
        metadata={"title": task.title[:120]},
    )
    task.delete()


@transaction.atomic
def assign_project_member(
    *, context: OrganizationContext, project: Project, user_id
) -> ProjectMembership:
    if context.membership.role not in COMPANY_ROLES:
        raise PermissionDenied(
            "Tylko właściciel lub administrator przypisuje członków."
        )
    if project.is_archived:
        raise PermissionDenied("Nie można przypisać członka do zarchiwizowanego projektu.")
    organization_membership = active_project_member(
        organization_id=project.organization_id, user_id=user_id
    )
    if organization_membership is None:
        raise ValidationError({"user_id": "Wybierz aktywnego kierownika lub edytora tej firmy."})
    membership, _created = ProjectMembership.objects.update_or_create(
        organization=project.organization,
        project=project,
        user_id=organization_membership.user_id,
        defaults={"is_active": True, "deactivated_at": None},
    )
    record_event(
        organization=project.organization,
        actor=context.membership.user,
        action="project.member_assigned",
        target_type="project_membership",
        target_id=membership.id,
        metadata={"user_id": str(user_id)},
    )
    return membership


@transaction.atomic
def remove_project_member(*, context: OrganizationContext, project: Project, membership_id):
    if context.membership.role not in COMPANY_ROLES:
        raise PermissionDenied("Tylko właściciel lub administrator firmy może usuwać przypisania.")
    try:
        membership = ProjectMembership.objects.select_for_update().get(
            id=membership_id, organization=project.organization, project=project, is_active=True
        )
    except ProjectMembership.DoesNotExist as error:
        raise ValidationError("Nie znaleziono aktywnego przypisania do projektu.") from error
    membership.is_active = False
    membership.deactivated_at = timezone.now()
    membership.save(update_fields=["is_active", "deactivated_at"])
    record_event(
        organization=project.organization,
        actor=context.membership.user,
        action="project.member_removed",
        target_type="project_membership",
        target_id=membership.id,
        metadata={"user_id": str(membership.user_id)},
    )
    return membership


@transaction.atomic
def save_map_positions(*, context: OrganizationContext, project: Project, positions: list[dict]):
    require_project_editor(context=context, project=project)
    folders = {
        str(folder_id): folder_id
        for folder_id in Folder.objects.filter(project=project, is_archived=False).values_list(
            "id", flat=True
        )
    }
    expected: dict[tuple[str, str], tuple[float, float]] = {}
    for value in positions:
        kind = value["node_kind"]
        node_id = str(value["node_id"])
        if kind == MapNodePosition.NodeKind.PROJECT:
            if node_id != str(project.id):
                raise ValidationError({"positions": "Układ zawiera obcy węzeł projektu."})
        elif kind == MapNodePosition.NodeKind.FOLDER:
            if node_id not in folders:
                raise ValidationError({"positions": "Układ zawiera folder spoza projektu."})
        else:
            raise ValidationError({"positions": "Nieprawidłowy typ węzła."})
        x, y = float(value["x"]), float(value["y"])
        if not math.isfinite(x) or not math.isfinite(y) or abs(x) > 100000 or abs(y) > 100000:
            raise ValidationError({"positions": "Współrzędne węzła są poza dozwolonym zakresem."})
        key = (kind, node_id)
        if key in expected:
            raise ValidationError({"positions": "Układ zawiera powtórzony węzeł."})
        expected[key] = (x, y)

    if not expected:
        return
    for (kind, node_id), (x, y) in expected.items():
        _position, _created = MapNodePosition.objects.update_or_create(
            project=project,
            node_kind=kind,
            node_id=UUID(node_id),
            defaults={
                "organization": project.organization,
                "x": x,
                "y": y,
                "updated_by": context.membership.user,
            },
        )
    record_event(
        organization=project.organization,
        actor=context.membership.user,
        action="project.map_layout_saved",
        target_type="project",
        target_id=project.id,
        metadata={"position_count": len(expected)},
    )
