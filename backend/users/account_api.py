from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from organizations.application.memberships import update_membership
from organizations.models import OrganizationMembership
from users.application.account_administration import (
    delete_account,
    require_platform_admin,
    update_account,
)
from users.application.notifications import NotificationError, send_plain_test_email

User = get_user_model()


class AccountChanges(serializers.Serializer):
    email = serializers.EmailField(required=False)
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    is_active = serializers.BooleanField(required=False)
    confirm_email = serializers.BooleanField(required=False)
    is_platform_admin = serializers.BooleanField(required=False)
    new_password = serializers.CharField(
        required=False, write_only=True, trim_whitespace=False, min_length=10
    )


class DeleteConfirmation(serializers.Serializer):
    confirmation_email = serializers.EmailField()


class TestEmailThrottle(UserRateThrottle):
    scope = "test-email"
    rate = "5/hour"


class TestEmailRecipient(serializers.Serializer):
    email = serializers.EmailField()


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([TestEmailThrottle])
def send_test_email_view(request):
    require_platform_admin(request.user)
    payload = TestEmailRecipient(data=request.data)
    payload.is_valid(raise_exception=True)
    try:
        send_plain_test_email(recipient=payload.validated_data["email"])
    except NotificationError as error:
        return Response({"message": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"message": "Serwer poczty przyjął wiadomość testową."})


class MembershipChanges(serializers.Serializer):
    role = serializers.ChoiceField(choices=OrganizationMembership.Role.choices, required=False)
    is_active = serializers.BooleanField(required=False)


def account_payload(user):
    return {
        "id": str(user.pk),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_active": user.is_active,
        "is_platform_admin": user.is_staff and user.is_superuser,
        "can_delete": not (user.is_staff or user.is_superuser),
        "email_verified": user.email_verified_at is not None,
        "must_change_password": user.must_change_password,
        "memberships": [
            {
                "id": str(member.pk),
                "organization_id": str(member.organization_id),
                "organization_name": member.organization.name,
                "role": member.role,
                "is_active": member.is_active,
            }
            for member in user.organization_memberships.all()
        ],
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def account_list(request):
    require_platform_admin(request.user)
    users = User.objects.order_by("email").prefetch_related(
        "organization_memberships__organization"
    )
    return Response({"accounts": [account_payload(user) for user in users]})


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def account_detail(request, user_id):
    require_platform_admin(request.user)
    target = get_object_or_404(User, pk=user_id)
    if request.method == "DELETE":
        payload = DeleteConfirmation(data=request.data)
        payload.is_valid(raise_exception=True)
        notification_sent = delete_account(
            actor=request.user, user_id=target.pk, **payload.validated_data
        )
        return Response({"status": "deleted", "notification_sent": notification_sent})
    payload = AccountChanges(data=request.data)
    payload.is_valid(raise_exception=True)
    target, notification_sent = update_account(
        actor=request.user, user_id=target.pk, changes=payload.validated_data
    )
    return Response({"account": account_payload(target), "notification_sent": notification_sent})


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def account_membership(request, user_id, membership_id):
    require_platform_admin(request.user)
    member = get_object_or_404(OrganizationMembership, user_id=user_id, pk=membership_id)
    payload = MembershipChanges(data=request.data)
    payload.is_valid(raise_exception=True)
    update_membership(
        organization=member.organization,
        actor=request.user,
        membership_id=member.pk,
        **payload.validated_data,
    )
    return Response({"status": "updated"})
