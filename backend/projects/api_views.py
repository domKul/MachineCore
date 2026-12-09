from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.models import OrganizationMembership
from identity.permissions import HasActiveOrganizationRole
from identity.serializers import MembershipReadSerializer
from projects.models import MachineNode, NodeTemplate, Project, ProjectMembership
from projects.serializers import (
    MachineNodeCreateSerializer,
    MachineNodeReadSerializer,
    MachineNodeUpdateSerializer,
    NodeTemplateApplySerializer,
    NodeTemplateCreateSerializer,
    NodeTemplateReadSerializer,
    ProjectArchiveSerializer,
    ProjectCreateSerializer,
    ProjectMemberCreateSerializer,
    ProjectMemberReadSerializer,
    ProjectReadSerializer,
    ProjectUpdateSerializer,
)
from projects.services import (
    InvalidProjectOperation,
    ProjectConflict,
    apply_node_template,
    archive_machine_node,
    archive_project,
    assign_project_member,
    can_edit_project,
    can_edit_structure,
    can_manage_project_members,
    can_view_project,
    create_machine_node,
    create_node_template,
    create_project,
    deactivate_project_member,
    is_organization_project_manager,
    update_machine_node,
    update_project,
)


def _project_or_404(request, organization_id, project_id, *, allow_archived=False):
    filters = {"id": project_id, "organization": request.active_organization}
    if not allow_archived:
        filters["archived_at__isnull"] = True
    project = Project.objects.filter(**filters).first()
    if project is None:
        raise Http404 from None
    if not can_view_project(
        project=project,
        organization_membership=request.active_membership,
        user=request.user,
    ):
        raise Http404 from None
    return project


def _validation_response(exc: DjangoValidationError):
    if hasattr(exc, "message_dict"):
        return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
    return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)


def _operation_error(exc: InvalidProjectOperation):
    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class ProjectListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def get(self, request, organization_id):
        projects = Project.objects.filter(organization=request.active_organization)
        can_include_archived = (
            request.query_params.get("include_archived") == "true"
            and is_organization_project_manager(request.active_membership)
        )
        if not can_include_archived:
            projects = projects.filter(archived_at__isnull=True)
        if not is_organization_project_manager(request.active_membership):
            projects = projects.filter(memberships__user=request.user, memberships__is_active=True)
        return Response(ProjectReadSerializer(projects.distinct(), many=True).data)

    def post(self, request, organization_id):
        if not is_organization_project_manager(request.active_membership):
            return Response({"detail": "Brak uprawnień do tworzenia projektu."}, status=403)
        serializer = ProjectCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            project = create_project(
                organization=request.active_organization,
                actor=request.user,
                **serializer.validated_data,
            )
        except IntegrityError:
            return Response({"code": "Kod projektu jest już używany."}, status=409)
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(ProjectReadSerializer(project).data, status=status.HTTP_201_CREATED)


class ProjectDetailView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def get(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        return Response(ProjectReadSerializer(project).data)

    def patch(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_edit_project(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do edycji projektu."}, status=403)
        serializer = ProjectUpdateSerializer(data=request.data, context={"project": project})
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        expected_version = values.pop("expected_version")
        try:
            project = update_project(
                project_id=project.pk,
                organization=request.active_organization,
                actor=request.user,
                expected_version=expected_version,
                values=values,
            )
        except ProjectConflict as exc:
            return Response({"detail": str(exc)}, status=409)
        except Project.DoesNotExist:
            raise Http404 from None
        except DjangoValidationError as exc:
            return _validation_response(exc)
        except IntegrityError:
            return Response({"code": "Kod projektu jest już używany."}, status=409)
        return Response(ProjectReadSerializer(project).data)


class ProjectArchiveView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def post(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_edit_project(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do archiwizacji projektu."}, status=403)
        serializer = ProjectArchiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            project = archive_project(
                project_id=project.pk,
                organization=request.active_organization,
                actor=request.user,
                expected_version=serializer.validated_data["expected_version"],
            )
        except ProjectConflict as exc:
            return Response({"detail": str(exc)}, status=409)
        except Project.DoesNotExist:
            raise Http404 from None
        return Response(ProjectReadSerializer(project).data)


class ProjectMembersView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def get(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        memberships = ProjectMembership.objects.filter(project=project).select_related("user")
        return Response(ProjectMemberReadSerializer(memberships, many=True).data)

    def post(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_manage_project_members(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do przypisywania osób."}, status=403)
        serializer = ProjectMemberCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            membership = assign_project_member(
                project=project,
                organization=request.active_organization,
                actor=request.user,
                **serializer.validated_data,
            )
        except InvalidProjectOperation as exc:
            return _operation_error(exc)
        except Project.DoesNotExist:
            raise Http404 from None
        return Response(
            ProjectMemberReadSerializer(membership).data, status=status.HTTP_201_CREATED
        )


class ProjectMemberDetailView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def delete(self, request, organization_id, project_id, membership_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_manage_project_members(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do zmiany składu projektu."}, status=403)
        try:
            membership = deactivate_project_member(
                membership_id=membership_id,
                project=project,
                organization=request.active_organization,
                actor=request.user,
            )
        except ProjectMembership.DoesNotExist:
            raise Http404 from None
        except Project.DoesNotExist:
            raise Http404 from None
        except ProjectConflict as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(ProjectMemberReadSerializer(membership).data)


class ProjectMemberCandidatesView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def get(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_manage_project_members(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do przypisywania osób."}, status=403)
        candidates = OrganizationMembership.objects.filter(
            organization=request.active_organization,
            is_active=True,
            organization__is_active=True,
            user__is_active=True,
        ).select_related("user")
        return Response(MembershipReadSerializer(candidates, many=True).data)


class MachineNodeListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def get(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        nodes = MachineNode.objects.filter(
            project=project, organization=request.active_organization, is_archived=False
        ).select_related("parent")
        return Response(MachineNodeReadSerializer(nodes, many=True).data)

    def post(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_edit_structure(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do edycji struktury."}, status=403)
        serializer = MachineNodeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            node = create_machine_node(
                project_id=project.pk,
                organization=request.active_organization,
                actor=request.user,
                values=dict(serializer.validated_data),
            )
        except Project.DoesNotExist:
            raise Http404 from None
        except InvalidProjectOperation as exc:
            return _operation_error(exc)
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(MachineNodeReadSerializer(node).data, status=status.HTTP_201_CREATED)


class MachineNodeDetailView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def patch(self, request, organization_id, project_id, node_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_edit_structure(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do edycji struktury."}, status=403)
        serializer = MachineNodeUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            node = update_machine_node(
                node_id=node_id,
                project=project,
                organization=request.active_organization,
                actor=request.user,
                values=dict(serializer.validated_data),
            )
        except MachineNode.DoesNotExist:
            raise Http404 from None
        except Project.DoesNotExist:
            raise Http404 from None
        except InvalidProjectOperation as exc:
            return _operation_error(exc)
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(MachineNodeReadSerializer(node).data)


class MachineNodeArchiveView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def post(self, request, organization_id, project_id, node_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_edit_structure(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do edycji struktury."}, status=403)
        try:
            count = archive_machine_node(
                node_id=node_id,
                project=project,
                organization=request.active_organization,
                actor=request.user,
            )
        except MachineNode.DoesNotExist:
            raise Http404 from None
        except Project.DoesNotExist:
            raise Http404 from None
        return Response({"archived_count": count})


class NodeTemplateListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def get(self, request, organization_id, project_id):
        _project_or_404(request, organization_id, project_id)
        templates = NodeTemplate.objects.filter(organization=request.active_organization)
        return Response(NodeTemplateReadSerializer(templates, many=True).data)

    def post(self, request, organization_id, project_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_edit_structure(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do tworzenia wzorców."}, status=403)
        serializer = NodeTemplateCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            template = create_node_template(
                node_id=serializer.validated_data["node_id"],
                project=project,
                organization=request.active_organization,
                actor=request.user,
                name=serializer.validated_data["name"],
            )
        except MachineNode.DoesNotExist:
            raise Http404 from None
        except Project.DoesNotExist:
            raise Http404 from None
        except InvalidProjectOperation as exc:
            return _operation_error(exc)
        except IntegrityError:
            return Response({"name": "Wzorzec o tej nazwie już istnieje."}, status=409)
        return Response(
            NodeTemplateReadSerializer(template).data, status=status.HTTP_201_CREATED
        )


class NodeTemplateApplyView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def post(self, request, organization_id, project_id, template_id):
        project = _project_or_404(request, organization_id, project_id)
        if not can_edit_structure(
            project=project, organization_membership=request.active_membership, user=request.user
        ):
            return Response({"detail": "Brak uprawnień do edycji struktury."}, status=403)
        serializer = NodeTemplateApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            nodes = apply_node_template(
                template_id=template_id,
                project_id=project.pk,
                organization=request.active_organization,
                actor=request.user,
                parent_id=serializer.validated_data.get("parent_id"),
            )
        except NodeTemplate.DoesNotExist:
            raise Http404 from None
        except Project.DoesNotExist:
            raise Http404 from None
        except InvalidProjectOperation as exc:
            return _operation_error(exc)
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(MachineNodeReadSerializer(nodes, many=True).data)
