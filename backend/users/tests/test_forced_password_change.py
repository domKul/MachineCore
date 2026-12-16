import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from rest_framework.test import APIClient

from users.models import User


@pytest.mark.django_db
def test_temporary_password_session_can_only_read_me_and_change_password():
    user = User.objects.create_user(
        email="new@example.com",
        password="temporary-password-1",
        is_active=True,
        email_verified_at=timezone.now(),
        must_change_password=True,
    )
    client = APIClient()
    client.force_login(user)

    projects = client.get("/api/v1/projects/")
    assert projects.status_code == 403
    assert projects.json()["error"]["code"] == "password_change_required"
    assert client.get("/api/v1/auth/me/").json()["user"]["must_change_password"] is True
    assert client.get("/admin/").status_code == 403

    changed = client.post(
        "/api/v1/auth/password/change/",
        {"current_password": "temporary-password-1", "new_password": "a-new-strong-password"},
        format="json",
    )
    assert changed.status_code == 200
    assert changed.json()["user"]["must_change_password"] is False
    user.refresh_from_db()
    assert user.must_change_password is False
    assert user.check_password("a-new-strong-password")
    assert client.get("/api/v1/auth/me/").json()["user"]["must_change_password"] is False
    assert client.get("/api/v1/projects/").status_code == 403  # no active company selected


@pytest.mark.django_db
def test_bootstrap_command_creates_only_one_forced_change_admin(monkeypatch):
    monkeypatch.setenv("MACHINECORE_ADMIN_EMAIL", "root@example.com")
    monkeypatch.setenv("MACHINECORE_ADMIN_PASSWORD", "a-bootstrap-admin-password")

    call_command("bootstrap_admin")
    admin = User.objects.get(email="root@example.com")
    assert admin.is_platform_admin
    assert admin.must_change_password

    with pytest.raises(CommandError, match="już istnieje"):
        call_command("bootstrap_admin")
