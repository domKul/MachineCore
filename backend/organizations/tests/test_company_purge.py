import uuid
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from catalog_costs.models import Component, PriceHistory
from files_notes.models import FileAsset
from files_notes.storage import file_path
from organizations.models import AuditLog, CompanyPurgeRecord, Organization, OrganizationMembership
from projects.models import Folder, Project
from users.models import User


@pytest.mark.django_db(transaction=True)
def test_company_purge_requires_platform_admin_and_exact_name(settings, tmp_path):
    settings.FILE_STORAGE_ROOT = tmp_path
    admin = User.objects.create_superuser(email="admin@example.com", password="strong-password")
    member = User.objects.create_user(email="member@example.com", password="strong-password")
    company = Organization.objects.create(name="Fabryka", slug="fabryka")
    other = Organization.objects.create(name="Inna", slug="inna")
    OrganizationMembership.objects.create(organization=company, user=member, role="owner")
    project = Project.objects.create(organization=company, name="Projekt", created_by=member)
    folder = Folder.objects.create(
        organization=company, project=project, name="Folder", created_by=member
    )
    key = uuid.uuid4().hex
    path = file_path(organization_id=company.id, storage_key=key)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"file")
    FileAsset.objects.create(
        organization=company,
        project=project,
        folder=folder,
        storage_key=key,
        original_name="file.txt",
        size_bytes=4,
        sha256="a" * 64,
        uploaded_by=member,
    )
    component = Component.objects.create(
        organization=company, name="Element", currency="PLN", created_by=member
    )
    PriceHistory.objects.create(
        organization=company,
        component=component,
        new_amount=Decimal("10"),
        new_currency="PLN",
        new_tax_basis="net",
        actor=member,
    )
    AuditLog.objects.create(
        organization=company, actor=member, action="test", target_type="company", target_id="1"
    )
    client = APIClient()
    url = f"/api/v1/organizations/platform/{company.id}/"
    client.force_authenticate(member)
    assert client.delete(url, {"confirmation_name": "Fabryka"}, format="json").status_code == 403
    client.force_authenticate(admin)
    assert client.delete(url, {"confirmation_name": "Inna"}, format="json").status_code == 400
    assert path.exists()
    assert client.delete(url, {"confirmation_name": "Fabryka"}, format="json").status_code == 204
    assert not Organization.objects.filter(pk=company.pk).exists()
    assert Organization.objects.filter(pk=other.pk).exists()
    assert User.objects.filter(pk=member.pk).exists()
    assert not path.parent.exists()
    assert CompanyPurgeRecord.objects.get(organization_id=company.id).storage_cleared


@pytest.mark.django_db
def test_purge_rejects_cross_company_cascade():
    admin = User.objects.create_superuser(email="admin@example.com", password="strong-password")
    company = Organization.objects.create(name="Fabryka", slug="fabryka")
    other = Organization.objects.create(name="Inna", slug="inna")
    project = Project.objects.create(organization=company, name="Projekt", created_by=admin)
    folder = Folder.objects.create(
        organization=other, project=project, name="Obcy", created_by=admin
    )
    client = APIClient()
    client.force_authenticate(admin)
    response = client.delete(
        f"/api/v1/organizations/platform/{company.id}/",
        {"confirmation_name": "Fabryka"},
        format="json",
    )
    assert response.status_code == 403
    assert Organization.objects.filter(pk=company.pk).exists()
    assert Folder.objects.filter(pk=folder.pk).exists()
    assert not CompanyPurgeRecord.objects.filter(organization_id=company.id).exists()
