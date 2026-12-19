from urllib.parse import parse_qs, urlparse

import pytest
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from users.models import User

pytestmark = pytest.mark.django_db


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_password_recovery_round_trip_and_replay():
    user = User.objects.create_user(
        email="reset@example.com",
        password="old-strong-password",
        is_active=True,
        email_verified_at=timezone.now(),
    )
    old_session = APIClient()
    old_session.force_login(user)
    client = APIClient()
    response = client.post(
        "/api/v1/auth/password-reset/", {"email": user.email}, format="json"
    )
    assert response.status_code == 202
    assert mail.outbox[0].to == [user.email]
    assert "Ustaw nowe hasło" in mail.outbox[0].alternatives[0].content
    url = next(word for word in mail.outbox[0].body.split() if "/password-reset?" in word)
    params = {key: values[0] for key, values in parse_qs(urlparse(url).query).items()}
    payload = {**params, "new_password": "a-new-strong-password"}
    response = client.post("/api/v1/auth/password-reset/confirm/", payload, format="json")
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.check_password("a-new-strong-password")
    assert not user.must_change_password
    assert old_session.get("/api/v1/auth/me/").status_code in (401, 403)
    assert client.post(
        "/api/v1/auth/password-reset/confirm/", payload, format="json"
    ).status_code == 400
    assert client.post(
        "/api/v1/auth/login/",
        {"email": user.email, "password": "a-new-strong-password"},
        format="json",
    ).status_code == 200


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_unknown_or_suspended_accounts_do_not_receive_reset_email(monkeypatch):
    sent = []
    monkeypatch.setattr(
        "users.application.authentication.send_styled_email", lambda **kw: sent.append(kw)
    )
    User.objects.create_user(
        email="blocked@example.com", password="old-strong-password",
        is_active=False, email_verified_at=timezone.now(),
    )
    client = APIClient()
    for email in ("missing@example.com", "blocked@example.com"):
        assert client.post(
            "/api/v1/auth/password-reset/", {"email": email}, format="json"
        ).status_code == 202
    assert not sent


def test_reset_requires_csrf():
    client = APIClient(enforce_csrf_checks=True)
    assert client.post(
        "/api/v1/auth/password-reset/", {"email": "reset@example.com"}, format="json"
    ).status_code == 403
