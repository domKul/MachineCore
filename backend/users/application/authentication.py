from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from users.application.notifications import send_styled_email

User = get_user_model()


def request_password_reset(*, email: str) -> None:
    normalized_email = User.objects.normalize_email(email)
    user = User.objects.filter(
        email=normalized_email, is_active=True, email_verified_at__isnull=False
    ).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    reset_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/password-reset?uid={uid}&token={token}"
    send_styled_email(
        subject="Zmiana hasła w MachineCore",
        recipient=user.email,
        context={
            "title": "Ustaw nowe hasło",
            "intro": "Otrzymaliśmy prośbę o zmianę hasła do Twojego konta MachineCore.",
            "action_url": reset_url,
            "action_label": "Ustaw nowe hasło",
            "detail": "Jeśli nie wysłano tej prośby, zignoruj wiadomość.",
        },
    )


@transaction.atomic
def confirm_password_reset(*, uid: str, token: str, password: str) -> None:
    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.select_for_update().get(
            pk=user_id, is_active=True, email_verified_at__isnull=False
        )
    except (ValueError, TypeError, OverflowError, User.DoesNotExist) as error:
        raise ValidationError("Link do zmiany hasła jest nieprawidłowy lub wygasł.") from error
    if not default_token_generator.check_token(user, token):
        raise ValidationError("Link do zmiany hasła jest nieprawidłowy lub wygasł.")
    validate_password(password, user)
    user.set_password(password)
    user.must_change_password = False
    user.session_version += 1
    user.save(update_fields=["password", "must_change_password", "session_version"])


def change_password(*, user, current_password: str, new_password: str) -> None:
    if not check_password(current_password, user.password):
        raise ValidationError({"current_password": "Aktualne hasło jest nieprawidłowe."})
    validate_password(new_password, user)
    user.set_password(new_password)
    user.must_change_password = False
    user.save(update_fields=["password", "must_change_password"])
