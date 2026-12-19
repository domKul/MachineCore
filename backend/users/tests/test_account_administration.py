import pytest
from django.conf import settings
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from organizations.models import Organization, OrganizationMembership
from projects.models import Project, ProjectMembership
from users.models import AccountAdministrationEvent, User

pytestmark = pytest.mark.django_db

ACCOUNTS = "/api/v1/auth/platform/accounts/"


def make_user(email, **kwargs):
    return User.objects.create_user(
        email=email,
        password="a-strong-test-password",
        is_active=True,
        email_verified_at=timezone.now(),
        **kwargs,
    )


@pytest.mark.parametrize("remember", [False, True])
def test_login_remember_me_controls_cookie_lifetime(remember):
    user = make_user("member@example.com")
    client = APIClient()
    response = client.post(
        "/api/v1/auth/login/",
        {"email": user.email, "password": "a-strong-test-password", "remember_me": remember},
        format="json",
    )
    assert response.status_code == 200
    cookie = response.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["max-age"] == (settings.SESSION_COOKIE_AGE if remember else "")


@pytest.fixture
def admin():
    return User.objects.create_superuser(
        email="admin@example.com", password="a-strong-admin-password"
    )


@pytest.fixture
def admin_client(admin):
    client = APIClient()
    client.force_login(admin)
    return client


def test_suspension_blocks_login_and_invalidates_old_sessions(admin_client):
    target = make_user("member@example.com")
    member_client = APIClient()
    member_client.force_login(target)
    assert member_client.get("/api/v1/auth/me/").status_code == 200
    response = admin_client.patch(f"{ACCOUNTS}{target.pk}/", {"is_active": False}, format="json")
    assert response.status_code == 200
    assert member_client.get("/api/v1/auth/me/").status_code in (401, 403)
    login = APIClient().post(
        "/api/v1/auth/login/",
        {"email": target.email, "password": "a-strong-test-password"},
        format="json",
    )
    assert login.status_code == 403
    assert (
        admin_client.patch(
            f"{ACCOUNTS}{target.pk}/", {"is_active": True}, format="json"
        ).status_code
        == 200
    )
    assert member_client.get("/api/v1/auth/me/").status_code in (401, 403)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_delete_preserves_projects_and_removes_access(admin_client):
    target = make_user("member@example.com")
    organization = Organization.objects.create(name="Firma", slug="firma")
    OrganizationMembership.objects.create(organization=organization, user=target, role="editor")
    project = Project.objects.create(organization=organization, name="Projekt", created_by=target)
    ProjectMembership.objects.create(organization=organization, project=project, user=target)
    target_id = target.pk
    url = f"{ACCOUNTS}{target_id}/"
    assert (
        admin_client.delete(
            url, {"confirmation_email": "wrong@example.com"}, format="json"
        ).status_code
        == 400
    )
    response = admin_client.delete(url, {"confirmation_email": target.email}, format="json")
    assert response.status_code == 200
    assert response.json()["notification_sent"] is True
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["member@example.com"]
    assert "trwale usunął" in mail.outbox[0].body
    assert "Konto zostało usunięte" in mail.outbox[0].alternatives[0].content
    assert not User.objects.filter(pk=target_id).exists()
    assert not OrganizationMembership.objects.filter(user_id=target_id).exists()
    assert not ProjectMembership.objects.filter(user_id=target_id).exists()
    project.refresh_from_db()
    assert project.created_by_id is None
    assert AccountAdministrationEvent.objects.filter(
        target_id=str(target_id), action="account.deleted"
    ).exists()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_delete_succeeds_when_notification_fails(admin_client, monkeypatch):
    def fail_send(*args, **kwargs):
        raise OSError("SMTP unavailable")

    monkeypatch.setattr("users.application.notifications.EmailMultiAlternatives.send", fail_send)
    user = make_user("deleted@example.com")
    response = admin_client.delete(
        f"{ACCOUNTS}{user.pk}/", {"confirmation_email": user.email}, format="json"
    )
    assert response.status_code == 200
    assert response.json()["notification_sent"] is False
    assert not User.objects.filter(pk=user.pk).exists()


def test_only_platform_admin_can_manage_accounts(admin, admin_client):
    user = make_user("member@example.com")
    client = APIClient()
    client.force_login(user)
    assert client.get(ACCOUNTS).status_code == 403
    assert (
        client.patch(f"{ACCOUNTS}{admin.pk}/", {"is_active": False}, format="json").status_code
        == 403
    )
    assert (
        admin_client.patch(
            f"{ACCOUNTS}{admin.pk}/", {"is_active": False}, format="json"
        ).status_code
        == 400
    )
    assert (
        admin_client.delete(
            f"{ACCOUNTS}{admin.pk}/", {"confirmation_email": admin.email}, format="json"
        ).status_code
        == 400
    )


def test_last_active_owner_cannot_be_removed(admin_client):
    owner = make_user("owner@example.com")
    organization = Organization.objects.create(name="Firma", slug="firma")
    OrganizationMembership.objects.create(organization=organization, user=owner, role="owner")
    url = f"{ACCOUNTS}{owner.pk}/"
    assert admin_client.patch(url, {"is_active": False}, format="json").status_code == 400
    assert (
        admin_client.delete(url, {"confirmation_email": owner.email}, format="json").status_code
        == 400
    )


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_admin_can_change_company_role_and_reset_password(admin_client):
    user = make_user("member@example.com")
    organization = Organization.objects.create(name="Firma", slug="firma")
    member = OrganizationMembership.objects.create(
        organization=organization, user=user, role="observer"
    )
    url = f"{ACCOUNTS}{user.pk}/"
    response = admin_client.patch(
        f"{url}memberships/{member.pk}/", {"role": "editor"}, format="json"
    )
    assert response.status_code == 200
    member.refresh_from_db()
    assert member.role == "editor"
    response = admin_client.patch(url, {"new_password": "a-new-temporary-password"}, format="json")
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.must_change_password
    assert user.check_password("a-new-temporary-password")
    assert "password" not in response.json()["account"]
    assert response.json()["notification_sent"] is True
    assert mail.outbox[0].to == [user.email]
    assert "a-new-temporary-password" in mail.outbox[0].body
    assert "/login" in mail.outbox[0].body
    assert "a-new-temporary-password" in mail.outbox[0].alternatives[0].content


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_block_sends_one_notification(admin_client):
    user = make_user("blocked@example.com")
    url = f"{ACCOUNTS}{user.pk}/"
    response = admin_client.patch(url, {"is_active": False}, format="json")
    assert response.json()["notification_sent"] is True
    assert mail.outbox[0].to == [user.email]
    assert "zablokowane" in mail.outbox[0].body
    assert "Hasło tymczasowe:" not in mail.outbox[0].body
    admin_client.patch(url, {"is_active": False}, format="json")
    assert len(mail.outbox) == 1


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_mail_failure_keeps_block_but_rolls_back_password(admin_client, monkeypatch):
    def fail_send(*args, **kwargs):
        raise OSError("SMTP unavailable")

    monkeypatch.setattr("users.application.notifications.EmailMultiAlternatives.send", fail_send)
    user = make_user("member@example.com")
    url = f"{ACCOUNTS}{user.pk}/"
    response = admin_client.patch(url, {"new_password": "a-new-temporary-password"}, format="json")
    assert response.status_code == 400
    user.refresh_from_db()
    assert user.check_password("a-strong-test-password")
    response = admin_client.patch(url, {"is_active": False}, format="json")
    assert response.status_code == 200
    assert response.json()["notification_sent"] is False
    user.refresh_from_db()
    assert not user.is_active


def test_suspended_login_explains_status_only_with_correct_password(admin_client):
    target = make_user("member@example.com")
    assert (
        admin_client.patch(
            f"{ACCOUNTS}{target.pk}/", {"is_active": False}, format="json"
        ).status_code
        == 200
    )
    client = APIClient()
    response = client.post(
        "/api/v1/auth/login/",
        {"email": target.email, "password": "a-strong-test-password"},
        format="json",
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_inactive"
    wrong = client.post(
        "/api/v1/auth/login/",
        {"email": target.email, "password": "wrong-password"},
        format="json",
    )
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "invalid_credentials"


def test_platform_admin_cannot_delete_another_admin(admin_client):
    other = User.objects.create_superuser(
        email="other@example.com", password="a-strong-other-password"
    )
    response = admin_client.delete(
        f"{ACCOUNTS}{other.pk}/", {"confirmation_email": other.email}, format="json"
    )
    assert response.status_code == 400
    assert User.objects.filter(pk=other.pk).exists()
    listing = admin_client.get(ACCOUNTS).json()["accounts"]
    assert (
        next(account for account in listing if account["id"] == str(other.pk))["can_delete"]
        is False
    )
