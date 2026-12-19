import pytest
from django.core import mail
from django.test import override_settings
from rest_framework.test import APIClient

from users.models import User

pytestmark = pytest.mark.django_db
URL = "/api/v1/auth/platform/test-email/"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_platform_admin_sends_plain_text_test_email():
    admin = User.objects.create_superuser(email="admin@example.com", password="strong-password")
    client = APIClient()
    client.force_login(admin)
    response = client.post(URL, {"email": "work@example.com"}, format="json")
    assert response.status_code == 200
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == ["work@example.com"]
    assert not message.alternatives
    assert "http" not in message.body
    assert "www." not in message.body


def test_test_email_requires_platform_admin():
    user = User.objects.create_user(email="member@example.com", is_active=True)
    client = APIClient()
    client.force_login(user)
    assert client.post(URL, {"email": "work@example.com"}, format="json").status_code == 403


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_test_email_reports_smtp_failure(monkeypatch):
    def fail_send(*args, **kwargs):
        raise OSError("SMTP unavailable")

    monkeypatch.setattr("users.application.notifications.send_mail", fail_send)
    admin = User.objects.create_superuser(email="admin2@example.com", password="strong-password")
    client = APIClient()
    client.force_login(admin)
    response = client.post(URL, {"email": "work@example.com"}, format="json")
    assert response.status_code == 503
    assert "SMTP" in response.json()["message"]
