import hashlib
import json
import logging

from django.conf import settings
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied as ApiPermissionDenied
from rest_framework.exceptions import ValidationError as ApiValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.serializers import BooleanField, CharField, EmailField, Serializer

from organizations.application.invitations import (
    accept_invitation,
    resend_verification,
    verify_email,
)
from users.application.authentication import (
    change_password,
    confirm_password_reset,
    request_password_reset,
)

logger = logging.getLogger(__name__)
User = get_user_model()


class LoginSerializer(Serializer):
    email = EmailField()
    password = CharField(trim_whitespace=False, write_only=True)
    remember_me = BooleanField(default=False)


class InvitationAcceptSerializer(Serializer):
    token = CharField(trim_whitespace=False)
    password = CharField(trim_whitespace=False, required=False, write_only=True)
    first_name = CharField(required=False, allow_blank=True, max_length=150)
    last_name = CharField(required=False, allow_blank=True, max_length=150)


class TokenSerializer(Serializer):
    token = CharField(trim_whitespace=False)


class EmailSerializer(Serializer):
    email = EmailField()


class PasswordResetSerializer(Serializer):
    uid = CharField()
    token = CharField(trim_whitespace=False)
    new_password = CharField(trim_whitespace=False, write_only=True)


class PasswordChangeSerializer(Serializer):
    current_password = CharField(trim_whitespace=False, write_only=True)
    new_password = CharField(trim_whitespace=False, write_only=True)


def _payload(request) -> dict:
    if len(request.body) > 16_384:
        raise ValueError("request_too_large")
    value = json.loads(request.body or b"{}")
    if not isinstance(value, dict):
        raise ValueError("invalid_json")
    return value


def _error(status_code: int, code: str, message: str, fields: dict | None = None):
    return JsonResponse(
        {"error": {"code": code, "message": message, "fields": fields or {}}},
        status=status_code,
    )


def _form_error(error: ValidationError):
    fields = getattr(error, "message_dict", None)
    if fields is None:
        fields = {"non_field_errors": error.messages}
    return _error(400, "validation_error", "Sprawdź wprowadzone dane.", fields)


def _rate_limited(request, *, scope: str, identity: str, limit: int, seconds: int) -> bool:
    remote_addr = request.META.get("REMOTE_ADDR", "unknown")
    value = f"{scope}:{remote_addr}:{identity.strip().lower()}".encode()
    key = f"auth-rate:{hashlib.sha256(value).hexdigest()}"
    if cache.add(key, 1, timeout=seconds):
        return False
    try:
        return cache.incr(key) > limit
    except ValueError:
        cache.set(key, 1, timeout=seconds)
        return False


@ensure_csrf_cookie
@require_GET
def csrf_cookie(request):
    return JsonResponse({"csrfToken": get_token(request)})


@csrf_protect
@require_POST
def login_view(request):
    try:
        payload = LoginSerializer(data=_payload(request))
        if not payload.is_valid():
            return _form_error(ValidationError(payload.errors))
    except (ValueError, json.JSONDecodeError):
        return _error(400, "invalid_request", "Nieprawidłowe dane żądania.")
    email = User.objects.normalize_email(payload.validated_data["email"])
    if _rate_limited(request, scope="login", identity=email, limit=10, seconds=60):
        return _error(429, "rate_limited", "Zbyt wiele prób. Spróbuj ponownie później.")
    user = authenticate(request, username=email, password=payload.validated_data["password"])
    if user is None:
        inactive = User.objects.filter(email=email, is_active=False).first()
        if inactive and check_password(payload.validated_data["password"], inactive.password):
            return _error(
                403,
                "account_inactive",
                "Twoje konto jest nieaktywne. Skontaktuj się z administratorem platformy.",
            )
        return _error(400, "invalid_credentials", "Nieprawidłowy e-mail lub hasło.")
    if user.email_verified_at is None:
        return _error(400, "invalid_credentials", "Nieprawidłowy e-mail lub hasło.")
    login(request, user)
    expiry = settings.SESSION_COOKIE_AGE if payload.validated_data["remember_me"] else 0
    request.session.set_expiry(expiry)
    return JsonResponse({"user": _user_payload(user)})


@csrf_protect
@require_POST
def invitation_accept_view(request):
    try:
        payload = InvitationAcceptSerializer(data=_payload(request))
        if not payload.is_valid():
            return _form_error(ValidationError(payload.errors))
        actor = request.user if request.user.is_authenticated else None
        invitation, _user = accept_invitation(actor=actor, **payload.validated_data)
    except (ValueError, json.JSONDecodeError):
        return _error(400, "invalid_request", "Nieprawidłowe dane żądania.")
    except PermissionDenied as error:
        return _error(403, "permission_denied", str(error))
    except ValidationError as error:
        return _form_error(error)
    except RuntimeError:
        logger.exception("invitation_email_delivery_failed")
        return _error(
            503,
            "email_unavailable",
            "Nie udało się wysłać wiadomości. Spróbuj ponownie.",
        )
    return JsonResponse(
        {
            "status": "verification_required" if invitation.accepted_at is None else "accepted",
            "message": (
                "Sprawdź pocztę i potwierdź adres e-mail."
                if invitation.accepted_at is None
                else "Zaproszenie zostało przyjęte."
            ),
        },
        status=202 if invitation.accepted_at is None else 200,
    )


@csrf_protect
@require_POST
def email_verification_view(request):
    try:
        payload = TokenSerializer(data=_payload(request))
        if not payload.is_valid():
            return _form_error(ValidationError(payload.errors))
        verify_email(token=payload.validated_data["token"])
    except (ValueError, json.JSONDecodeError):
        return _error(400, "invalid_request", "Nieprawidłowe dane żądania.")
    except ValidationError as error:
        return _form_error(error)
    return JsonResponse({"status": "verified", "message": "Adres e-mail został potwierdzony."})


@csrf_protect
@require_POST
def resend_verification_view(request):
    try:
        payload = EmailSerializer(data=_payload(request))
        if not payload.is_valid():
            return JsonResponse(
                {"message": "Jeśli konto wymaga potwierdzenia, wyślemy wiadomość."},
                status=202,
            )
        email = User.objects.normalize_email(payload.validated_data["email"])
    except (ValueError, json.JSONDecodeError):
        return JsonResponse(
            {"message": "Jeśli konto wymaga potwierdzenia, wyślemy wiadomość."},
            status=202,
        )
    if not _rate_limited(request, scope="verify", identity=email, limit=3, seconds=3600):
        try:
            resend_verification(email=email)
        except RuntimeError:
            logger.exception("verification_email_delivery_failed")
    return JsonResponse(
        {"message": "Jeśli konto wymaga potwierdzenia, wyślemy wiadomość."},
        status=202,
    )


@csrf_protect
@require_POST
def password_reset_request_view(request):
    try:
        payload = EmailSerializer(data=_payload(request))
        if not payload.is_valid():
            return JsonResponse(
                {"message": "Jeśli konto istnieje, wyślemy instrukcje zmiany hasła."},
                status=202,
            )
        email = User.objects.normalize_email(payload.validated_data["email"])
    except (ValueError, json.JSONDecodeError):
        return JsonResponse(
            {"message": "Jeśli konto istnieje, wyślemy instrukcje zmiany hasła."},
            status=202,
        )
    if not _rate_limited(request, scope="password-reset", identity=email, limit=3, seconds=3600):
        try:
            request_password_reset(email=email)
        except Exception:
            logger.exception("password_reset_email_delivery_failed")
    return JsonResponse(
        {"message": "Jeśli konto istnieje, wyślemy instrukcje zmiany hasła."},
        status=202,
    )


@csrf_protect
@require_POST
def password_reset_confirm_view(request):
    try:
        payload = PasswordResetSerializer(data=_payload(request))
        if not payload.is_valid():
            return _form_error(ValidationError(payload.errors))
        confirm_password_reset(
            uid=payload.validated_data["uid"],
            token=payload.validated_data["token"],
            password=payload.validated_data["new_password"],
        )
    except (ValueError, json.JSONDecodeError):
        return _error(400, "invalid_request", "Nieprawidłowe dane żądania.")
    except ValidationError as error:
        return _form_error(error)
    return JsonResponse({"status": "password_updated", "message": "Hasło zostało zmienione."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    if request.user.email_verified_at is None:
        raise ApiPermissionDenied("Potwierdź adres e-mail.")
    return Response({"user": _user_payload(request.user)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    logout(request)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def password_change_view(request):
    payload = PasswordChangeSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    try:
        change_password(user=request.user, **payload.validated_data)
    except ValidationError as error:
        if getattr(error, "message_dict", None):
            raise ApiValidationError(error.message_dict) from error
        raise ApiValidationError(error.messages) from error
    update_session_auth_hash(request, request.user)
    return Response({"status": "password_updated", "user": _user_payload(request.user)})


def _user_payload(user) -> dict:
    return {
        "id": str(user.pk),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email_verified": user.email_verified_at is not None,
        "is_platform_admin": user.is_platform_admin,
        "must_change_password": user.must_change_password,
    }
