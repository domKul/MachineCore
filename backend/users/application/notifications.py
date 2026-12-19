from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail
from django.template.loader import render_to_string


class NotificationError(Exception):
    """The account email could not be submitted to the mail server."""


def send_plain_test_email(*, recipient: str) -> None:
    if settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
        raise NotificationError("Skonfiguruj SMTP, aby wysłać wiadomość testową.")
    try:
        sent = send_mail(
            subject="Test poczty MachineCore",
            message=(
                "To jest testowa wiadomość z MachineCore.\n\n"
                "Jeśli ją otrzymujesz, wiadomość testowa dotarła do skrzynki."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
        if sent != 1:
            raise NotificationError("Nie udało się wysłać wiadomości testowej.")
    except Exception:
        raise NotificationError("Nie udało się wysłać wiadomości. Sprawdź SMTP.") from None


def send_styled_email(*, recipient: str, subject: str, context: dict):
    message = EmailMultiAlternatives(
        subject=subject,
        body=render_to_string("users/email/account.txt", context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient],
    )
    message.attach_alternative(render_to_string("users/email/account.html", context), "text/html")
    if message.send(fail_silently=False) != 1:
        raise NotificationError("Nie udało się wysłać wiadomości.")


def send_account_notification(*, recipient: str, kind: str, password=None, organization=None):
    if settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
        raise NotificationError("Skonfiguruj SMTP, aby wysłać wiadomość o koncie.")

    messages = {
        "created": (
            "Witaj w MachineCore — Twoje konto jest gotowe",
            "Witaj w MachineCore",
            f"Utworzono dla Ciebie konto w firmie {organization}. "
            "Poniżej znajdziesz dane potrzebne do pierwszego logowania.",
        ),
        "reset": (
            "Nowe hasło tymczasowe w MachineCore",
            "Ustawiono hasło tymczasowe",
            "Administrator ustawił nowe hasło tymczasowe do Twojego konta.",
        ),
        "blocked": (
            "Konto MachineCore zostało zablokowane",
            "Konto zostało zablokowane",
            "Administrator zablokował Twoje konto. Logowanie jest obecnie niedostępne.",
        ),
        "deleted": (
            "Konto MachineCore zostało usunięte",
            "Konto zostało usunięte",
            "Administrator trwale usunął Twoje konto MachineCore. Logowanie jest niedostępne.",
        ),
    }
    subject, title, intro = messages[kind]
    context = {
        "title": title,
        "intro": intro,
        "recipient": recipient,
        "password": password,
        "login_url": f"{settings.FRONTEND_BASE_URL.rstrip('/')}/login" if password else None,
        "action_label": "Zaloguj się do MachineCore" if password else None,
        "created": kind == "created",
    }
    try:
        send_styled_email(recipient=recipient, subject=subject, context=context)
    except Exception:
        raise NotificationError(
            "Nie udało się wysłać wiadomości. Sprawdź konfigurację SMTP i spróbuj ponownie."
        ) from None
