from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from audit.services import record_audit
from identity.models import (
    EmailVerificationToken,
    OrganizationInvitation,
    OrganizationMembership,
)
from identity.permissions import (
    MANAGE_ORGANIZATION_ROLES,
    HasActiveOrganizationRole,
)
from identity.serializers import (
    CredentialsSerializer,
    EmailVerificationConfirmSerializer,
    EmailVerificationRequestSerializer,
    InvitationAcceptSerializer,
    InvitationCreateSerializer,
    MembershipReadSerializer,
    MembershipUpdateSerializer,
    OrganizationCreateSerializer,
    OrganizationReadSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
)
from identity.services import (
    IdentityConflict,
    InvalidInvitation,
    InvitationDeliveryFailed,
    accept_invitation,
    can_assign_role,
    create_email_verification,
    create_invitation,
    create_organization,
    update_membership,
)
from identity.tokens import hash_token

User = get_user_model()


def _organization_memberships(user):
    return OrganizationMembership.objects.select_related("organization").filter(
        user=user,
        is_active=True,
        organization__is_active=True,
    )


def _organization_read_response(request, organization, membership, http_status=status.HTTP_200_OK):
    data = OrganizationReadSerializer(
        organization,
        context={"request": request, "memberships": {organization.pk: membership}},
    ).data
    return Response(data, status=http_status)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfCookieView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"detail": "CSRF cookie set."})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = CredentialsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            record_audit(action="auth.login.failed")
            return Response(
                {"detail": "Nieprawidłowy e-mail lub hasło."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        request.session.pop("active_organization_id", None)
        login(request, user, backend=settings.AUTHENTICATION_BACKENDS[0])
        record_audit(action="auth.login.succeeded", actor=user)
        return Response({"detail": "Zalogowano."})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        record_audit(action="auth.logout", actor=request.user)
        logout(request)
        return Response({"detail": "Wylogowano."})


class SessionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        memberships = list(_organization_memberships(request.user))
        organizations = [membership.organization for membership in memberships]
        membership_map = {membership.organization_id: membership for membership in memberships}
        return Response(
            {
                "user": {
                    "id": request.user.pk,
                    "email": request.user.email,
                    "first_name": request.user.first_name,
                    "last_name": request.user.last_name,
                    "is_staff": request.user.is_staff,
                    "email_verified": request.user.email_verified_at is not None,
                },
                "organizations": OrganizationReadSerializer(
                    organizations,
                    many=True,
                    context={"request": request, "memberships": membership_map},
                ).data,
                "active_organization_id": str(request.active_organization.pk)
                if request.active_organization
                else None,
            }
        )


@method_decorator(csrf_protect, name="dispatch")
class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            return Response({"detail": "Nieprawidłowe aktualne hasło."}, status=400)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        record_audit(action="auth.password.changed", actor=request.user)
        return Response({"detail": "Hasło zostało zmienione."})


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetRequestView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email=serializer.validated_data["email"], is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            query = urlencode({"uid": uid, "token": token})
            url = f"{settings.FRONTEND_BASE_URL}/password-reset/confirm?{query}"
            send_mail(
                subject="Reset hasła w MachineCore",
                message=f"Aby ustawić nowe hasło, otwórz: {url}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
        return Response({"detail": "Jeśli konto istnieje, wysłaliśmy instrukcję resetu hasła."})


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetConfirmView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user_id = force_str(urlsafe_base64_decode(serializer.validated_data["uid"]))
            user = User.objects.get(pk=user_id, is_active=True)
        except (ValueError, TypeError, OverflowError, User.DoesNotExist):
            user = None
        if not user or not default_token_generator.check_token(
            user, serializer.validated_data["token"]
        ):
            return Response({"detail": "Link resetu jest nieprawidłowy lub wygasł."}, status=400)
        try:
            validate_password(serializer.validated_data["new_password"], user)
        except DjangoValidationError as exc:
            return Response({"new_password": exc.messages}, status=400)
        user.set_password(serializer.validated_data["new_password"])
        if user.email_verified_at is None:
            user.email_verified_at = timezone.now()
            user.save(update_fields=["password", "email_verified_at"])
        else:
            user.save(update_fields=["password"])
        record_audit(action="auth.password.reset", actor=user)
        return Response({"detail": "Hasło zostało ustawione. Możesz się zalogować."})


@method_decorator(csrf_protect, name="dispatch")
class EmailVerificationRequestView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "email_verification"

    def post(self, request):
        serializer = EmailVerificationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email=serializer.validated_data["email"],
            is_active=True,
            email_verified_at__isnull=True,
        ).first()
        if user:
            try:
                create_email_verification(user=user)
            except Exception:
                record_audit(action="auth.email_verification.delivery_failed", actor=user)
        return Response(
            {"detail": "Jeśli konto wymaga potwierdzenia, wysłaliśmy wiadomość e-mail."}
        )


@method_decorator(csrf_protect, name="dispatch")
class EmailVerificationConfirmView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EmailVerificationConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            verification = (
                EmailVerificationToken.objects.select_for_update()
                .select_related("user")
                .filter(token_hash=hash_token(serializer.validated_data["token"]))
                .first()
            )
            if (
                verification is None
                or verification.used_at is not None
                or verification.expires_at <= timezone.now()
                or not verification.user.is_active
            ):
                return Response(
                    {"detail": "Link potwierdzający jest nieprawidłowy lub wygasł."}, status=400
                )
            verification.used_at = timezone.now()
            verification.save(update_fields=["used_at"])
            verification.user.email_verified_at = timezone.now()
            verification.user.save(update_fields=["email_verified_at"])
            record_audit(action="auth.email.verified", actor=verification.user)
        return Response({"detail": "Adres e-mail został potwierdzony. Możesz się zalogować."})


class OrganizationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        memberships = list(_organization_memberships(request.user))
        organizations = [membership.organization for membership in memberships]
        return Response(
            OrganizationReadSerializer(
                organizations,
                many=True,
                context={
                    "request": request,
                    "memberships": {m.organization_id: m for m in memberships},
                },
            ).data
        )

    def post(self, request):
        if not request.user.is_staff:
            return Response({"detail": "Brak uprawnień."}, status=403)
        serializer = OrganizationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            organization = create_organization(owner=request.user, **serializer.validated_data)
        except IntegrityError:
            return Response({"slug": "Ten identyfikator organizacji jest zajęty."}, status=409)
        request.session["active_organization_id"] = str(organization.pk)
        membership = OrganizationMembership.objects.get(
            organization=organization, user=request.user
        )
        return _organization_read_response(
            request, organization, membership, status.HTTP_201_CREATED
        )


class OrganizationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, organization_id):
        membership = (
            _organization_memberships(request.user).filter(organization_id=organization_id).first()
        )
        if membership is None:
            raise Http404
        return _organization_read_response(request, membership.organization, membership)


class OrganizationSwitchView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, organization_id):
        membership = (
            _organization_memberships(request.user).filter(organization_id=organization_id).first()
        )
        if membership is None:
            record_audit(action="organization.switch.denied", actor=request.user)
            raise Http404
        request.session["active_organization_id"] = str(membership.organization_id)
        record_audit(
            action="organization.switch.succeeded",
            actor=request.user,
            organization=membership.organization,
            target=membership.organization,
        )
        return _organization_read_response(request, membership.organization, membership)


class OrganizationMembersView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]
    required_organization_roles = MANAGE_ORGANIZATION_ROLES

    def get(self, request, organization_id):
        members = OrganizationMembership.objects.filter(
            organization=request.active_organization
        ).select_related("user")
        return Response(MembershipReadSerializer(members, many=True).data)


class OrganizationMemberDetailView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]
    required_organization_roles = MANAGE_ORGANIZATION_ROLES

    def patch(self, request, organization_id, membership_id):
        target = get_object_or_404(
            OrganizationMembership.objects.select_related("user"),
            id=membership_id,
            organization=request.active_organization,
        )
        serializer = MembershipUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            target = update_membership(
                actor=request.user,
                actor_membership=request.active_membership,
                target=target,
                role=serializer.validated_data.get("role"),
                is_active=serializer.validated_data.get("is_active"),
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=403)
        except IdentityConflict as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response(MembershipReadSerializer(target).data)


class OrganizationInvitationsView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]
    required_organization_roles = MANAGE_ORGANIZATION_ROLES

    def get(self, request, organization_id):
        invitations = OrganizationInvitation.objects.filter(
            organization=request.active_organization
        ).only("id", "email", "role", "created_at", "expires_at", "revoked_at", "accepted_at")
        return Response(
            [
                {
                    "id": str(invite.id),
                    "email": invite.email,
                    "role": invite.role,
                    "created_at": invite.created_at,
                    "expires_at": invite.expires_at,
                    "revoked_at": invite.revoked_at,
                    "accepted_at": invite.accepted_at,
                }
                for invite in invitations
            ]
        )

    def post(self, request, organization_id):
        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not can_assign_role(request.active_membership, serializer.validated_data["role"]):
            return Response({"detail": "Nie możesz nadać tej roli."}, status=403)
        try:
            invitation = create_invitation(
                organization=request.active_organization,
                issuer=request.user,
                issuer_membership=request.active_membership,
                **serializer.validated_data,
            )
        except IdentityConflict as exc:
            return Response({"detail": str(exc)}, status=409)
        except InvitationDeliveryFailed:
            return Response(
                {"detail": "Nie udało się wysłać zaproszenia. Spróbuj ponownie."}, status=503
            )
        return Response(
            {
                "id": str(invitation.id),
                "email": invitation.email,
                "role": invitation.role,
                "expires_at": invitation.expires_at,
            },
            status=status.HTTP_201_CREATED,
        )


class OrganizationInvitationRevokeView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]
    required_organization_roles = MANAGE_ORGANIZATION_ROLES

    @transaction.atomic
    def post(self, request, organization_id, invitation_id):
        invitation = get_object_or_404(
            OrganizationInvitation.objects.select_for_update(),
            id=invitation_id,
            organization=request.active_organization,
        )
        if (
            invitation.accepted_at
            or invitation.revoked_at
            or invitation.expires_at <= timezone.now()
        ):
            return Response({"detail": "Zaproszenie nie jest już aktywne."}, status=409)
        invitation.revoked_at = timezone.now()
        invitation.save(update_fields=["revoked_at"])
        record_audit(
            action="organization.invitation.revoked",
            actor=request.user,
            organization=request.active_organization,
            target=invitation,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(csrf_protect, name="dispatch")
class InvitationAcceptView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "invitation_accept"

    def post(self, request):
        serializer = InvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        try:
            accepted_user, membership = accept_invitation(
                token=serializer.validated_data["token"],
                password=serializer.validated_data.get("password"),
                user=user,
            )
        except IdentityConflict as exc:
            return Response({"detail": str(exc)}, status=409)
        except InvalidInvitation:
            return Response({"detail": "Zaproszenie jest nieprawidłowe lub wygasło."}, status=400)
        except DjangoValidationError as exc:
            return Response({"password": getattr(exc, "messages", [str(exc)])}, status=400)
        if user is None:
            login(request, accepted_user, backend=settings.AUTHENTICATION_BACKENDS[0])
        request.session["active_organization_id"] = str(membership.organization_id)
        return Response(
            {
                "detail": "Zaproszenie zaakceptowane.",
                "organization_id": str(membership.organization_id),
                "email": accepted_user.email,
            }
        )
