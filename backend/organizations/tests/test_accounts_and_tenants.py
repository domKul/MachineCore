import hashlib
import re

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings
from rest_framework.test import APIClient

from organizations.application.invitations import accept_invitation, create_invitation, verify_email
from organizations.application.memberships import update_membership
from organizations.application.organizations import create_organization_for_platform_admin
from organizations.application.user_provisioning import create_company_user
from organizations.models import Organization, OrganizationInvitation, OrganizationMembership
from users.models import User


@pytest.fixture
def owner_and_organization(db):
    owner = User.objects.create_user(
        email="owner@example.com", password="a-strong-password", is_active=True
    )
    organization = Organization.objects.create(name="Fabryka", slug="fabryka")
    membership = OrganizationMembership.objects.create(
        organization=organization, user=owner, role=OrganizationMembership.Role.OWNER
    )
    return owner, organization, membership


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_invitation_is_hashed_single_use_and_activates_only_after_email_verification(
    owner_and_organization, django_capture_on_commit_callbacks
):
    owner, organization, _ = owner_and_organization
    with django_capture_on_commit_callbacks(execute=True):
        invitation = create_invitation(
            organization=organization,
            actor=owner,
            email="New.User@example.com",
            role=OrganizationMembership.Role.EDITOR,
        )

    assert invitation.email == "new.user@example.com"
    assert len(mail.outbox) == 1
    invitation_html = mail.outbox[0].alternatives[0].content
    assert "Przyjmij zaproszenie" in invitation_html
    assert "Fabryka" in invitation_html
    assert "/invitations/accept?token=" in invitation_html
    raw_invitation_token = re.search(r"token=([^\s]+)", mail.outbox[0].body).group(1)
    assert invitation.token_hash == hashlib.sha256(raw_invitation_token.encode()).hexdigest()
    assert raw_invitation_token not in invitation.token_hash

    with django_capture_on_commit_callbacks(execute=True):
        _invitation, invited_user = accept_invitation(
            token=raw_invitation_token,
            actor=None,
            password="another-strong-password",
        )
    assert invited_user is not None
    assert invited_user.is_active is False
    assert not OrganizationMembership.objects.filter(user=invited_user).exists()

    raw_verification_token = re.search(r"token=([^\s]+)", mail.outbox[1].body).group(1)
    assert "Potwierdź adres e-mail" in mail.outbox[1].alternatives[0].content
    verified_user = verify_email(token=raw_verification_token)
    assert verified_user.is_active is True
    membership = OrganizationMembership.objects.get(user=verified_user, organization=organization)
    assert membership.role == OrganizationMembership.Role.EDITOR

    with pytest.raises(ValidationError):
        accept_invitation(token=raw_invitation_token, actor=None)
    with pytest.raises(ValidationError):
        verify_email(token=raw_verification_token)


@pytest.mark.django_db
def test_only_owner_can_be_demoted_and_last_owner_is_protected(owner_and_organization):
    owner, organization, membership = owner_and_organization

    with pytest.raises(ValidationError, match="ostatniego administratora"):
        update_membership(
            organization=organization,
            actor=owner,
            membership_id=membership.id,
            role=OrganizationMembership.Role.EDITOR,
        )


@pytest.mark.django_db
def test_company_admin_cannot_assign_owner_role(owner_and_organization):
    _owner, organization, _owner_membership = owner_and_organization
    admin = User.objects.create_user(
        email="admin@example.com", password="a-strong-password", is_active=True
    )
    OrganizationMembership.objects.create(
        organization=organization, user=admin, role=OrganizationMembership.Role.EDITOR
    )
    editor = User.objects.create_user(
        email="editor@example.com", password="a-strong-password", is_active=True
    )
    editor_membership = OrganizationMembership.objects.create(
        organization=organization, user=editor, role=OrganizationMembership.Role.EDITOR
    )

    with pytest.raises(PermissionDenied):
        update_membership(
            organization=organization,
            actor=admin,
            membership_id=editor_membership.id,
            role=OrganizationMembership.Role.OWNER,
        )


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_platform_admin_provisions_company_without_customer_data_membership(
    django_capture_on_commit_callbacks,
):
    platform_admin = User.objects.create_superuser(
        email="platform@example.com", password="a-strong-password"
    )

    with django_capture_on_commit_callbacks(execute=True):
        organization = create_organization_for_platform_admin(
            actor=platform_admin,
            name="Nowa firma",
            owner_email="owner@customer.example",
        )

    assert not OrganizationMembership.objects.filter(
        organization=organization, user=platform_admin
    ).exists()
    invitation = OrganizationInvitation.objects.get(organization=organization)
    assert invitation.email == "owner@customer.example"
    assert invitation.role == OrganizationMembership.Role.OWNER
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_active_organization_context_blocks_cross_tenant_access(owner_and_organization):
    owner, _organization, _membership = owner_and_organization
    other_organization = Organization.objects.create(name="Inna", slug="inna")
    client = APIClient()
    client.force_authenticate(owner)
    session = client.session
    session["active_organization_id"] = str(other_organization.id)
    session.save()

    response = client.get("/api/v1/organizations/active/")

    assert response.status_code == 403


@pytest.mark.django_db
def test_organization_list_contains_only_companies_with_active_membership(owner_and_organization):
    owner, organization, _membership = owner_and_organization
    other_organization = Organization.objects.create(name="Inna", slug="inna")
    other_user = User.objects.create_user(
        email="other@example.com", password="a-strong-password", is_active=True
    )
    OrganizationMembership.objects.create(
        organization=other_organization,
        user=other_user,
        role=OrganizationMembership.Role.OWNER,
    )
    client = APIClient()
    client.force_authenticate(owner)

    response = client.get("/api/v1/organizations/")

    assert response.status_code == 200
    assert [item["id"] for item in response.data["organizations"]] == [str(organization.id)]


@pytest.mark.django_db
def test_user_cannot_switch_to_company_without_membership(owner_and_organization):
    owner, organization, _membership = owner_and_organization
    other_organization = Organization.objects.create(name="Inna", slug="inna")
    client = APIClient()
    client.force_authenticate(owner)
    session = client.session
    session["active_organization_id"] = str(organization.id)
    session.save()

    response = client.post(
        "/api/v1/organizations/switch/",
        {"organization_id": str(other_organization.id)},
        format="json",
    )

    assert response.status_code == 403
    assert client.session["active_organization_id"] == str(organization.id)


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_platform_admin_can_switch_to_any_company_and_create_user(owner_and_organization):
    platform_admin = User.objects.create_superuser(
        email="platform@example.com", password="a-strong-password"
    )
    _owner, organization, _membership = owner_and_organization
    client = APIClient()
    client.force_authenticate(platform_admin)

    organizations = client.get("/api/v1/organizations/")
    assert organizations.status_code == 200
    assert str(organization.id) in [item["id"] for item in organizations.data["organizations"]]

    switched = client.post(
        "/api/v1/organizations/switch/",
        {"organization_id": str(organization.id)},
        format="json",
    )
    assert switched.status_code == 200
    active = client.get("/api/v1/organizations/active/")
    assert active.status_code == 200
    assert active.data["role"] == OrganizationMembership.Role.OWNER

    created = client.post(
        "/api/v1/organizations/active/members/",
        {"email": "new@example.com", "password": "long-safe-temp-password", "role": "editor"},
        format="json",
    )
    assert created.status_code == 201
    user = User.objects.get(email="new@example.com")
    assert user.check_password("long-safe-temp-password")
    assert user.must_change_password is True
    assert user.email_verified_at is not None
    assert created.data["role"] == OrganizationMembership.Role.EDITOR
    assert mail.outbox[0].to == ["new@example.com"]
    assert "long-safe-temp-password" in mail.outbox[0].body
    assert "/login" in mail.outbox[0].body
    creation_html = mail.outbox[0].alternatives[0].content
    assert "Witaj w MachineCore" in creation_html
    assert "Zaloguj się do MachineCore" in creation_html
    assert "long-safe-temp-password" in creation_html

    generated = client.post(
        "/api/v1/organizations/active/members/",
        {"email": "generated@example.com", "role": "observer"},
        format="json",
    )
    assert generated.status_code == 201
    generated_user = User.objects.get(email="generated@example.com")
    temporary = re.search(r"Hasło tymczasowe: (\S+)", mail.outbox[1].body).group(1)
    assert generated_user.check_password(temporary)
    assert generated_user.must_change_password


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_failed_provisioning_email_rolls_back(owner_and_organization, monkeypatch):
    _owner, organization, _membership = owner_and_organization
    admin = User.objects.create_superuser(
        email="platform@example.com", password="a-strong-password"
    )

    def fail_send(*args, **kwargs):
        raise OSError("SMTP unavailable")

    monkeypatch.setattr("users.application.notifications.EmailMultiAlternatives.send", fail_send)
    with pytest.raises(ValidationError, match="Nie udało się wysłać"):
        create_company_user(
            organization=organization, actor=admin, email="failed@example.com", role="editor"
        )
    assert not User.objects.filter(email="failed@example.com").exists()


@pytest.mark.django_db
def test_company_user_provisioning_rejects_non_platform_actor(owner_and_organization):
    owner, organization, _membership = owner_and_organization
    with pytest.raises(PermissionDenied):
        create_company_user(
            organization=organization,
            actor=owner,
            email="new@example.com",
            password="long-safe-temp-password",
            role=OrganizationMembership.Role.EDITOR,
        )
