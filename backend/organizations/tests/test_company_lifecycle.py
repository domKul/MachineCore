import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from organizations.models import Organization, OrganizationMembership
from users.models import User


@pytest.mark.django_db
def test_platform_admin_archives_and_restores_without_deleting_tenant_data():
    admin = User.objects.create_superuser(
        email="platform@example.com", password="a-strong-password"
    )
    member = User.objects.create_user(email="member@example.com", password="a-strong-password")
    organization = Organization.objects.create(name="Fabryka", slug="fabryka")
    membership = OrganizationMembership.objects.create(
        organization=organization, user=member, role=OrganizationMembership.Role.OWNER
    )
    client = APIClient()
    client.force_authenticate(admin)
    status_url = f"/api/v1/organizations/platform/{organization.id}/status/"
    assert client.post(status_url, {"is_active": False}, format="json").status_code == 200
    assert OrganizationMembership.objects.filter(pk=membership.pk).exists()
    assert client.get("/api/v1/organizations/").json()["organizations"] == []
    assert (
        len(client.get("/api/v1/organizations/?include_archived=true").json()["organizations"]) == 1
    )
    assert client.post(status_url, {"is_active": True}, format="json").status_code == 200
    organization.refresh_from_db()
    assert organization.is_active
    client.force_authenticate(member)
    assert client.post(status_url, {"is_active": False}, format="json").status_code == 403


@pytest.mark.django_db
def test_company_logo_is_private_and_rejects_non_images(settings, tmp_path):
    settings.FILE_STORAGE_ROOT = tmp_path
    admin = User.objects.create_superuser(
        email="platform@example.com", password="a-strong-password"
    )
    member = User.objects.create_user(email="member@example.com", password="a-strong-password")
    outsider = User.objects.create_user(email="outsider@example.com", password="a-strong-password")
    client = APIClient()
    client.force_authenticate(admin)
    url = "/api/v1/organizations/platform/"
    bad = SimpleUploadedFile("logo.png", b"not an image", content_type="image/png")
    assert client.post(url, {"name": "Zła", "logo": bad}, format="multipart").status_code == 400
    image = SimpleUploadedFile("logo.png", b"\x89PNG\r\n\x1a\nexample", content_type="image/png")
    response = client.post(url, {"name": "Fabryka", "logo": image}, format="multipart")
    assert response.status_code == 201
    organization = Organization.objects.get(pk=response.json()["organization"]["id"])
    logo_url = response.json()["organization"]["logo_url"]
    OrganizationMembership.objects.create(
        organization=organization, user=member, role=OrganizationMembership.Role.OBSERVER
    )
    client.force_authenticate(outsider)
    assert client.get(logo_url).status_code == 404
    client.force_authenticate(member)
    logo = client.get(logo_url)
    assert logo.status_code == 200
    assert logo["Content-Type"] == "image/png"
    logo.close()
