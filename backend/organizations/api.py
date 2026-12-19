from django.db import IntegrityError
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import APIException, NotFound
from rest_framework.exceptions import PermissionDenied as ApiPermissionDenied
from rest_framework.exceptions import ValidationError as ApiValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from files_notes.storage import file_path
from organizations.application.access import (
    membership_for,
    require_active_context,
    require_company_admin,
)
from organizations.application.audit import record_event
from organizations.application.invitations import (
    create_invitation,
    delete_invitation,
    resend_invitation,
    revoke_invitation,
)
from organizations.application.memberships import update_membership
from organizations.application.organizations import (
    create_organization_for_platform_admin,
    set_organization_active,
    update_organization,
)
from organizations.application.user_provisioning import create_company_user
from organizations.models import Organization, OrganizationInvitation, OrganizationMembership
from organizations.serializers import (
    CompanyPurgeSerializer,
    CompanyUserCreateSerializer,
    OrganizationInvitationCreateSerializer,
    OrganizationInvitationSerializer,
    OrganizationMembershipSerializer,
    OrganizationMembershipUpdateSerializer,
    OrganizationStatusSerializer,
    OrganizationSummarySerializer,
    OrganizationUpdateSerializer,
    PlatformOrganizationCreateSerializer,
)
from platform_administration.company_purge import permanently_delete_company


class CompanyPurgeConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Nie można bezpiecznie usunąć powiązanych danych firmy."


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organization_list_view(request):
    if request.user.is_platform_admin:
        include_archived = request.query_params.get("include_archived") == "true"
        organization_query = Organization.objects.all()
        if not include_archived:
            organization_query = organization_query.filter(is_active=True)
        organizations = [
            {**OrganizationSummarySerializer(org).data, "role": OrganizationMembership.Role.OWNER}
            for org in organization_query
        ]
        active_id = request.session.get("active_organization_id")
        if active_id and not any(item["id"] == str(active_id) for item in organizations):
            request.session.pop("active_organization_id", None)
            active_id = None
        return Response({"active_organization_id": active_id, "organizations": organizations})
    memberships = OrganizationMembership.objects.filter(
        user=request.user,
        is_active=True,
        organization__is_active=True,
    ).select_related("organization")
    organizations = []
    for membership in memberships:
        organizations.append(
            {
                **OrganizationSummarySerializer(membership.organization).data,
                "role": membership.role,
            }
        )
    active_id = request.session.get("active_organization_id")
    if active_id and not memberships.filter(organization_id=active_id).exists():
        request.session.pop("active_organization_id", None)
        active_id = None
    return Response({"active_organization_id": active_id, "organizations": organizations})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def organization_switch_view(request):
    organization_id = request.data.get("organization_id")
    if not organization_id:
        raise ApiValidationError({"organization_id": "Wybierz firmę."})
    membership = membership_for(request.user, organization_id)
    request.session.cycle_key()
    request.session["active_organization_id"] = str(membership.organization_id)
    record_event(
        organization=membership.organization,
        actor=request.user,
        action="organization.switched",
        target_type="organization",
        target_id=membership.organization_id,
    )
    return Response({"organization": OrganizationSummarySerializer(membership.organization).data})


@api_view(["POST"])
@permission_classes([IsAdminUser])
def platform_organization_create_view(request):
    payload = PlatformOrganizationCreateSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    organization = create_organization_for_platform_admin(
        actor=request.user,
        name=payload.validated_data["name"],
        owner_email=payload.validated_data.get("owner_email", ""),
        logo_upload=payload.validated_data.get("logo"),
    )
    return Response(
        {
            "organization": OrganizationSummarySerializer(organization).data,
            "owner_invitation_sent": bool(payload.validated_data.get("owner_email")),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([IsAdminUser])
def platform_organization_status_view(request, organization_id):
    payload = OrganizationStatusSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    organization = get_object_or_404(Organization, pk=organization_id)
    organization = set_organization_active(
        actor=request.user,
        organization=organization,
        is_active=payload.validated_data["is_active"],
    )
    if not organization.is_active and request.session.get("active_organization_id") == str(
        organization.id
    ):
        request.session.pop("active_organization_id", None)
    return Response(OrganizationSummarySerializer(organization).data)


@api_view(["DELETE"])
@permission_classes([IsAdminUser])
def platform_organization_delete_view(request, organization_id):
    get_object_or_404(Organization, pk=organization_id)
    payload = CompanyPurgeSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    try:
        permanently_delete_company(
            actor=request.user, organization_id=organization_id, **payload.validated_data
        )
    except IntegrityError as error:
        raise CompanyPurgeConflict() from error
    if request.session.get("active_organization_id") == str(organization_id):
        request.session.pop("active_organization_id", None)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organization_logo_view(request, organization_id):
    organization = get_object_or_404(Organization, pk=organization_id)
    if request.user.is_platform_admin:
        allowed = True
    else:
        allowed = (
            organization.is_active
            and OrganizationMembership.objects.filter(
                organization=organization,
                user=request.user,
                is_active=True,
            ).exists()
        )
    if not allowed or not organization.logo_storage_key:
        raise NotFound()
    try:
        path = file_path(
            organization_id=organization.id,
            storage_key=organization.logo_storage_key,
        )
        image = path.open("rb")
    except (OSError, ValueError):
        raise NotFound() from None
    response = FileResponse(image, content_type=organization.logo_content_type)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def active_organization_view(request):
    context = require_active_context(request)
    if request.method == "GET":
        data = OrganizationSummarySerializer(context.organization).data
        data["role"] = context.membership.role
        return Response(data)
    require_company_admin(context)
    payload = OrganizationUpdateSerializer(data=request.data, partial=True)
    payload.is_valid(raise_exception=True)
    organization = update_organization(
        organization=context.organization,
        actor=request.user,
        changes=payload.validated_data,
    )
    data = OrganizationSummarySerializer(organization).data
    data["role"] = context.membership.role
    return Response(data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def organization_member_list_view(request):
    context = require_active_context(request)
    require_company_admin(context)
    if request.method == "POST":
        if not request.user.is_platform_admin:
            raise ApiPermissionDenied(
                "Tylko administrator platformy może tworzyć konta bez zaproszenia."
            )
        payload = CompanyUserCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        membership = create_company_user(
            organization=context.organization,
            actor=request.user,
            **payload.validated_data,
        )
        return Response(
            OrganizationMembershipSerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )
    members = OrganizationMembership.objects.filter(
        organization=context.organization
    ).select_related("user")
    return Response({"members": OrganizationMembershipSerializer(members, many=True).data})


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def organization_member_detail_view(request, membership_id):
    context = require_active_context(request)
    require_company_admin(context)
    if request.method == "DELETE":
        membership = update_membership(
            organization=context.organization,
            actor=request.user,
            membership_id=membership_id,
            is_active=False,
        )
        if membership.user_id == request.user.pk:
            request.session.pop("active_organization_id", None)
        return Response(status=status.HTTP_204_NO_CONTENT)
    payload = OrganizationMembershipUpdateSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    membership = update_membership(
        organization=context.organization,
        actor=request.user,
        membership_id=membership_id,
        **payload.validated_data,
    )
    return Response(OrganizationMembershipSerializer(membership).data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def organization_invitation_list_view(request):
    context = require_active_context(request)
    require_company_admin(context)
    if request.method == "GET":
        invitations = OrganizationInvitation.objects.filter(
            organization=context.organization
        ).select_related("created_by")
        return Response(
            {"invitations": OrganizationInvitationSerializer(invitations, many=True).data}
        )
    payload = OrganizationInvitationCreateSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    invitation = create_invitation(
        organization=context.organization,
        actor=request.user,
        **payload.validated_data,
    )
    return Response(
        OrganizationInvitationSerializer(invitation).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def organization_invitation_revoke_view(request, invitation_id):
    context = require_active_context(request)
    revoke_invitation(
        organization=context.organization,
        actor=request.user,
        invitation_id=invitation_id,
    )
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def organization_invitation_delete_view(request, invitation_id):
    context = require_active_context(request)
    delete_invitation(
        organization=context.organization, actor=request.user, invitation_id=invitation_id
    )
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def organization_invitation_resend_view(request, invitation_id):
    context = require_active_context(request)
    resend_invitation(
        organization=context.organization,
        actor=request.user,
        invitation_id=invitation_id,
    )
    return Response({"status": "sent"}, status=status.HTTP_202_ACCEPTED)
