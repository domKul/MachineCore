import re

import pytest
from django.core import mail
from django.test import override_settings
from rest_framework.test import APIClient

from audit.models import AuditLog
from identity.models import OrganizationInvitation, OrganizationMembership, OrganizationRole
from organizations.models import Organization
from users.models import User


@pytest.fixture
def owner(db):
    return User.objects.create_superuser(
        email="owner@example.com", password="StrongPass!234", first_name="Owner"
    )


@pytest.fixture
def tenants(owner):
    first = Organization.objects.create(name="First", slug="first")
    second = Organization.objects.create(name="Second", slug="second")
    first_membership = OrganizationMembership.objects.create(
        organization=first, user=owner, role=OrganizationRole.OWNER
    )
    OrganizationMembership.objects.create(
        organization=second, user=owner, role=OrganizationRole.OWNER
    )
    return first, second, first_membership


@pytest.mark.django_db
def test_login_requires_verified_email_and_sets_session(owner):
    client = APIClient(enforce_csrf_checks=True)
    client.get("/api/v1/auth/csrf/")
    csrf = client.cookies["csrftoken"].value
    response = client.post(
        "/api/v1/auth/login/",
        {"email": owner.email, "password": "StrongPass!234"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert response.status_code == 200
    assert client.get("/api/v1/auth/session/").status_code == 200

    owner.email_verified_at = None
    owner.save(update_fields=["email_verified_at"])
    client.post("/api/v1/auth/logout/", {}, format="json", HTTP_X_CSRFTOKEN=csrf)
    client.get("/api/v1/auth/csrf/")
    csrf = client.cookies["csrftoken"].value
    response = client.post(
        "/api/v1/auth/login/",
        {"email": owner.email, "password": "StrongPass!234"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_active_organization_is_membership_scoped(owner, tenants):
    first, second, _ = tenants
    client = APIClient()
    client.force_login(owner)
    session = client.session
    session["active_organization_id"] = str(first.pk)
    session.save()

    allowed = client.get(f"/api/v1/organizations/{first.pk}/members/")
    denied = client.get(f"/api/v1/organizations/{second.pk}/members/")
    assert allowed.status_code == 200
    assert denied.status_code == 403

    owner.organization_memberships.filter(organization=second).update(is_active=False)
    switched = client.post(f"/api/v1/organizations/{second.pk}/switch/", {}, format="json")
    assert switched.status_code == 404
    client.get("/api/v1/auth/session/")
    assert client.session.get("active_organization_id") == str(first.pk)


@pytest.mark.django_db
def test_invitation_token_is_hashed_single_use_and_email_bound(owner, tenants):
    first, _, membership = tenants
    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        mail.outbox.clear()
        client = APIClient()
        client.force_login(owner)
        session = client.session
        session["active_organization_id"] = str(first.pk)
        session.save()
        response = client.post(
            f"/api/v1/organizations/{first.pk}/invitations/",
            {"email": "new-user@example.com", "role": "engineer"},
            format="json",
        )
    assert response.status_code == 201
    invitation = OrganizationInvitation.objects.get(pk=response.json()["id"])
    assert invitation.token_hash not in mail.outbox[0].body
    token = re.search(r"token=([^\s]+)", mail.outbox[0].body).group(1)

    accept = APIClient()
    accepted = accept.post(
        "/api/v1/invitations/accept/",
        {"token": token, "password": "StrongerPass!234"},
        format="json",
    )
    replay = APIClient().post("/api/v1/invitations/accept/", {"token": token}, format="json")
    assert accepted.status_code == 200
    assert replay.status_code == 400
    created = User.objects.get(email="new-user@example.com")
    assert created.email_verified_at is not None
    assert OrganizationMembership.objects.filter(
        organization=first, user=created, role=OrganizationRole.ENGINEER
    ).exists()


@pytest.mark.django_db
def test_last_owner_cannot_be_removed(owner, tenants):
    first, _, membership = tenants
    client = APIClient()
    client.force_login(owner)
    session = client.session
    session["active_organization_id"] = str(first.pk)
    session.save()
    response = client.patch(
        f"/api/v1/organizations/{first.pk}/members/{membership.pk}/",
        {"is_active": False},
        format="json",
    )
    assert response.status_code == 409
    membership.refresh_from_db()
    assert membership.is_active


@pytest.mark.django_db
def test_public_signup_is_not_registered():
    response = APIClient().post("/api/v1/auth/register/", {}, format="json")
    assert response.status_code == 404


@pytest.mark.django_db
def test_audit_entries_are_append_only(owner, tenants):
    first, _, _ = tenants
    entry = AuditLog.objects.create(action="test.entry", actor=owner, organization=first)
    entry.action = "changed"
    with pytest.raises(RuntimeError):
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()
    with pytest.raises(RuntimeError):
        AuditLog.objects.filter(pk=entry.pk).update(action="changed in bulk")
    with pytest.raises(RuntimeError):
        AuditLog.objects.filter(pk=entry.pk).delete()


@pytest.mark.django_db
def test_revoked_invitation_cannot_be_accepted(owner, tenants):
    first, _, _ = tenants
    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        mail.outbox.clear()
        client = APIClient()
        client.force_login(owner)
        session = client.session
        session["active_organization_id"] = str(first.pk)
        session.save()
        created = client.post(
            f"/api/v1/organizations/{first.pk}/invitations/",
            {"email": "revoked@example.com", "role": "viewer"},
            format="json",
        )
    token = re.search(r"token=([^\s]+)", mail.outbox[0].body).group(1)
    revoked = client.post(
        f"/api/v1/organizations/{first.pk}/invitations/{created.json()['id']}/revoke/",
        {},
        format="json",
    )
    accepted = APIClient().post(
        "/api/v1/invitations/accept/",
        {"token": token, "password": "StrongerPass!234"},
        format="json",
    )
    assert revoked.status_code == 204
    assert accepted.status_code == 400
