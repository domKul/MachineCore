from django.db import IntegrityError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import APIException
from rest_framework.exceptions import ValidationError as ApiValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from organizations.application.access import require_active_context, require_company_admin
from organizations.application.project_access import (
    list_project_member_options,
    project_member_roles,
)
from platform_administration.project_purge import change_project_lifecycle
from projects.application.authorization import (
    COMPANY_ROLES,
    can_edit_project_content,
    can_manage_project,
)
from projects.application.progress import folder_progress, project_progress
from projects.application.workspace import (
    assign_project_member,
    create_folder,
    create_project_with_folders,
    create_task,
    delete_task,
    remove_project_member,
    reorder_folders,
    save_map_positions,
    set_folder_archived,
    set_project_archived,
    set_task_archived,
    set_task_completed,
    update_folder,
    update_project,
    update_task,
)
from projects.models import Folder, MapNodePosition, Project, ProjectMembership, Task
from projects.serializers import (
    ArchiveSerializer,
    FolderCreateSerializer,
    FolderOrderSerializer,
    FolderSerializer,
    FolderUpdateSerializer,
    MapLayoutSerializer,
    ProjectCreateSerializer,
    ProjectLifecycleSerializer,
    ProjectMemberCandidateSerializer,
    ProjectMemberCreateSerializer,
    ProjectMemberSerializer,
    ProjectSummarySerializer,
    ProjectUpdateSerializer,
    TaskCompleteSerializer,
    TaskCreateSerializer,
    TaskSerializer,
    TaskUpdateSerializer,
)


class ProjectLifecycleConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Nie można bezpiecznie usunąć powiązanych danych projektu."


def _include_archived(request) -> bool:
    value = request.query_params.get("include_archived", "false").lower()
    if value not in {"true", "false", "1", "0"}:
        raise ApiValidationError({"include_archived": "Użyj wartości true albo false."})
    return value in {"true", "1"}


def _project_for_context(context, project_id) -> Project:
    return get_object_or_404(
        Project.objects.select_related("organization", "created_by"),
        id=project_id,
        organization=context.organization,
    )


def _folder_for_context(context, folder_id) -> Folder:
    return get_object_or_404(
        Folder.objects.select_related("project", "organization"),
        id=folder_id,
        organization=context.organization,
    )


def _task_for_context(context, task_id) -> Task:
    return get_object_or_404(
        Task.objects.select_related("project", "folder", "organization"),
        id=task_id,
        organization=context.organization,
    )


def _project_payload(project: Project, context) -> dict:
    role = context.membership.role
    company_manager = role in COMPANY_ROLES
    folders = list(
        Folder.objects.filter(project=project, is_archived=False).order_by(
            "sort_order", "created_at", "id"
        )
    )
    tasks_by_folder = {}
    for task in Task.objects.filter(
        project=project, folder__in=folders, is_archived=False
    ).order_by("created_at", "id"):
        tasks_by_folder.setdefault(task.folder_id, []).append(TaskSerializer(task).data)
    positions = list(
        MapNodePosition.objects.filter(project=project).filter(
            Q(node_kind=MapNodePosition.NodeKind.PROJECT, node_id=project.id)
            | Q(node_kind=MapNodePosition.NodeKind.FOLDER, node_id__in=[f.id for f in folders])
        )
    )
    return {
        "project": ProjectSummarySerializer(project).data,
        "folders": [
            {
                **FolderSerializer(folder).data,
                **folder_progress(folder),
                "tasks": tasks_by_folder.get(folder.id, []),
            }
            for folder in folders
        ],
        "progress": project_progress(project),
        "map_positions": [
            {
                "node_kind": position.node_kind,
                "node_id": str(position.node_id),
                "x": position.x,
                "y": position.y,
            }
            for position in positions
        ],
        "permissions": {
            "manage_project": can_manage_project(context=context, project=project)
            and not project.is_archived,
            "edit_content": can_edit_project_content(context=context, project=project)
            and not project.is_archived,
            "manage_members": company_manager and not project.is_archived,
        },
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def project_list_create_view(request):
    context = require_active_context(request)
    if request.method == "GET":
        include_archived = _include_archived(request)
        projects = (
            Project.objects.filter(organization=context.organization)
            .order_by("created_at", "id")
            .annotate(
                tasks_total=Count(
                    "tasks",
                    filter=Q(tasks__is_archived=False, tasks__folder__is_archived=False),
                ),
                tasks_completed=Count(
                    "tasks",
                    filter=Q(
                        tasks__is_archived=False,
                        tasks__folder__is_archived=False,
                        tasks__is_completed=True,
                    ),
                ),
            )
        )
        if not include_archived:
            projects = projects.filter(is_archived=False)
        payload = []
        for project in projects:
            total = project.tasks_total
            completed = project.tasks_completed
            payload.append(
                {
                    **ProjectSummarySerializer(project).data,
                    **{
                        "tasks_total": total,
                        "tasks_completed": completed,
                        "progress_percent": round(completed * 100 / total) if total else 0,
                    },
                    "permissions": {
                        "manage_lifecycle": can_manage_project(context=context, project=project),
                        "delete_project": context.membership.role in COMPANY_ROLES,
                        "manage_project": can_manage_project(context=context, project=project)
                        and not project.is_archived,
                        "edit_content": can_edit_project_content(context=context, project=project)
                        and not project.is_archived,
                    },
                }
            )
        return Response({"projects": payload})

    serializer = ProjectCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    project = create_project_with_folders(context=context, **serializer.validated_data)
    return Response(_project_payload(project, context), status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def project_lifecycle_view(request):
    context = require_active_context(request)
    payload = ProjectLifecycleSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    try:
        change_project_lifecycle(context=context, **payload.validated_data)
    except IntegrityError as error:
        raise ProjectLifecycleConflict() from error
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def project_detail_view(request, project_id):
    context = require_active_context(request)
    project = _project_for_context(context, project_id)
    if request.method == "GET":
        return Response(_project_payload(project, context))
    serializer = ProjectUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_project(context=context, project=project, **serializer.validated_data)
    project.refresh_from_db()
    return Response(_project_payload(project, context))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def project_archive_view(request, project_id):
    context = require_active_context(request)
    project = _project_for_context(context, project_id)
    serializer = ArchiveSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    set_project_archived(context=context, project=project, **serializer.validated_data)
    return Response(_project_payload(project, context))


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def project_folder_list_create_view(request, project_id):
    context = require_active_context(request)
    project = _project_for_context(context, project_id)
    if request.method == "GET":
        folders = Folder.objects.filter(project=project)
        if not _include_archived(request):
            folders = folders.filter(is_archived=False)
        return Response(
            {"folders": [{**FolderSerializer(f).data, **folder_progress(f)} for f in folders]}
        )
    serializer = FolderCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = dict(serializer.validated_data)
    parent_id = values.pop("parent_folder_id", None)
    parent_folder = None
    if parent_id is not None:
        parent_folder = get_object_or_404(
            Folder.objects.filter(
                organization=context.organization, project=project, is_archived=False
            ),
            id=parent_id,
        )
    folder = create_folder(context=context, project=project, parent_folder=parent_folder, **values)
    return Response(
        {**FolderSerializer(folder).data, **folder_progress(folder)},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def project_folder_reorder_view(request, project_id):
    context = require_active_context(request)
    project = _project_for_context(context, project_id)
    serializer = FolderOrderSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    reorder_folders(context=context, project=project, **serializer.validated_data)
    folders = Folder.objects.filter(project=project, is_archived=False)
    return Response(
        {"folders": [{**FolderSerializer(f).data, **folder_progress(f)} for f in folders]}
    )


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def folder_detail_view(request, folder_id):
    context = require_active_context(request)
    folder = _folder_for_context(context, folder_id)
    if request.method == "GET":
        tasks = Task.objects.filter(folder=folder, is_archived=False)
        return Response(
            {
                "folder": {**FolderSerializer(folder).data, **folder_progress(folder)},
                "tasks": TaskSerializer(tasks, many=True).data,
            }
        )
    serializer = FolderUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_folder(context=context, folder=folder, **serializer.validated_data)
    folder.refresh_from_db()
    return Response({**FolderSerializer(folder).data, **folder_progress(folder)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def folder_archive_view(request, folder_id):
    context = require_active_context(request)
    folder = _folder_for_context(context, folder_id)
    serializer = ArchiveSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    set_folder_archived(context=context, folder=folder, **serializer.validated_data)
    return Response({**FolderSerializer(folder).data, **folder_progress(folder)})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def folder_task_list_create_view(request, folder_id):
    context = require_active_context(request)
    folder = _folder_for_context(context, folder_id)
    if request.method == "GET":
        tasks = Task.objects.filter(folder=folder)
        if not _include_archived(request):
            tasks = tasks.filter(is_archived=False)
        return Response({"tasks": TaskSerializer(tasks, many=True).data})
    serializer = TaskCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    task = create_task(context=context, folder=folder, **serializer.validated_data)
    return Response(TaskSerializer(task).data, status=status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def task_detail_view(request, task_id):
    context = require_active_context(request)
    task = _task_for_context(context, task_id)
    if request.method == "DELETE":
        delete_task(context=context, task=task)
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = TaskUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_task(context=context, task=task, **serializer.validated_data)
    task.refresh_from_db()
    return Response(TaskSerializer(task).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def task_complete_view(request, task_id):
    context = require_active_context(request)
    task = _task_for_context(context, task_id)
    payload = TaskCompleteSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    set_task_completed(context=context, task=task, **payload.validated_data)
    task.refresh_from_db()
    return Response(TaskSerializer(task).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def task_archive_view(request, task_id):
    context = require_active_context(request)
    task = _task_for_context(context, task_id)
    serializer = ArchiveSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    set_task_archived(context=context, task=task, **serializer.validated_data)
    task.refresh_from_db()
    return Response(TaskSerializer(task).data)


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def project_map_layout_view(request, project_id):
    context = require_active_context(request)
    project = _project_for_context(context, project_id)
    if request.method == "GET":
        return Response(_project_payload(project, context)["map_positions"])
    serializer = MapLayoutSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    save_map_positions(context=context, project=project, **serializer.validated_data)
    return Response(_project_payload(project, context)["map_positions"])


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def project_member_list_create_view(request, project_id):
    context = require_active_context(request)
    project = _project_for_context(context, project_id)
    require_company_admin(context)
    if request.method == "GET":
        members = ProjectMembership.objects.filter(
            project=project, is_active=True, user__is_active=True
        ).select_related("user", "organization")
        assigned_ids = set(members.values_list("user_id", flat=True))
        member_serializer_context = {
            "organization_roles": project_member_roles(
                organization_id=context.organization.id,
                user_ids=assigned_ids,
            )
        }
        candidates = list_project_member_options(
            organization_id=context.organization.id,
            exclude_user_ids=assigned_ids,
        )
        return Response(
            {
                "members": ProjectMemberSerializer(
                    members, many=True, context=member_serializer_context
                ).data,
                "candidates": ProjectMemberCandidateSerializer(candidates, many=True).data,
            }
        )
    serializer = ProjectMemberCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    membership = assign_project_member(
        context=context, project=project, **serializer.validated_data
    )
    membership = ProjectMembership.objects.select_related("user", "organization").get(
        pk=membership.pk
    )
    role_mapping = project_member_roles(
        organization_id=context.organization.id,
        user_ids={membership.user_id},
    )
    return Response(
        ProjectMemberSerializer(membership, context={"organization_roles": role_mapping}).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def project_member_detail_view(request, project_id, membership_id):
    context = require_active_context(request)
    project = _project_for_context(context, project_id)
    remove_project_member(context=context, project=project, membership_id=membership_id)
    return Response(status=status.HTTP_204_NO_CONTENT)
