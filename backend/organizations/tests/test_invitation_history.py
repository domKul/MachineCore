import hashlib
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

from organizations.application.invitations import accept_invitation, delete_invitation
from organizations.models import (
    AuditLog,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)
from users.models import User

pytestmark = pytest.mark.django_db


def test_delete_invitation_revokes_link_and_keeps_audit():
    owner = User.objects.create_user(email="owner@example.com", is_active=True)
    organization = Organization.objects.create(name="Firma", slug="firma")
    OrganizationMembership.objects.create(organization=organization, user=owner, role="owner")
    token = "test-invitation-token"
    invitation = OrganizationInvitation.objects.create(
        organization=organization, email="new@example.com", role="editor",
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=timezone.now() + timedelta(days=1), created_by=owner,
    )
    invitation_id = invitation.pk
    delete_invitation(organization=organization, actor=owner, invitation_id=invitation_id)
    assert not OrganizationInvitation.objects.filter(pk=invitation_id).exists()
    assert AuditLog.objects.filter(
        organization=organization, action="invitation.deleted", target_id=str(invitation_id)
    ).exists()
    with pytest.raises(ValidationError):
        accept_invitation(token=token, actor=None)


def test_delete_is_scoped_to_company_and_admin():
    owner = User.objects.create_user(email="owner@example.com", is_active=True)
    editor = User.objects.create_user(email="editor@example.com", is_active=True)
    organization = Organization.objects.create(name="Firma", slug="firma")
    other = Organization.objects.create(name="Inna", slug="inna")
    OrganizationMembership.objects.create(organization=organization, user=owner, role="owner")
    OrganizationMembership.objects.create(organization=organization, user=editor, role="editor")
    invitation = OrganizationInvitation.objects.create(
        organization=other, email="new@example.com", role="editor",
        token_hash="a" * 64, expires_at=timezone.now() + timedelta(days=1),
    )
    client = APIClient()
    client.force_authenticate(owner)
    session = client.session
    session["active_organization_id"] = str(organization.pk)
    session.save()
    url = f"/api/v1/organizations/active/invitations/{invitation.pk}/"
    assert client.delete(url).status_code == 400
    client.force_authenticate(editor)
    assert client.delete(url).status_code == 403
    assert OrganizationInvitation.objects.filter(pk=invitation.pk).exists()


def test_deleting_accepted_invitation_preserves_membership():
    owner = User.objects.create_user(email="owner@example.com", is_active=True)
    member = User.objects.create_user(email="member@example.com", is_active=True)
    organization = Organization.objects.create(name="Firma", slug="firma")
    OrganizationMembership.objects.create(organization=organization, user=owner, role="owner")
    membership = OrganizationMembership.objects.create(
        organization=organization, user=member, role="editor"
    )
    invitation = OrganizationInvitation.objects.create(
        organization=organization, email=member.email, role="editor", token_hash="b" * 64,
        expires_at=timezone.now() + timedelta(days=1), accepted_at=timezone.now(),
        claimed_by=member,
    )
    delete_invitation(organization=organization, actor=owner, invitation_id=invitation.pk)
    assert OrganizationMembership.objects.filter(pk=membership.pk, is_active=True).exists()
