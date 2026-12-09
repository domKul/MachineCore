import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditLog
from component_catalog.models import OrganizationComponent
from identity.models import OrganizationMembership, OrganizationRole
from organizations.models import Organization
from users.models import User


def catalog_url(organization):
    return f"/api/v1/organizations/{organization.pk}/catalog/"


def select_organization(client, organization):
    session = client.session
    session["active_organization_id"] = str(organization.pk)
    session.save()


@pytest.fixture
def workspace(db):
    owner = User.objects.create_superuser(
        email="catalog-owner@example.com", password="StrongPass!234"
    )
    engineer = User.objects.create_user(
        email="catalog-engineer@example.com",
        password="StrongPass!234",
        email_verified_at=timezone.now(),
    )
    first = Organization.objects.create(name="First", slug="catalog-first")
    second = Organization.objects.create(name="Second", slug="catalog-second")
    OrganizationMembership.objects.create(
        organization=first, user=owner, role=OrganizationRole.OWNER
    )
    OrganizationMembership.objects.create(
        organization=second, user=owner, role=OrganizationRole.OWNER
    )
    OrganizationMembership.objects.create(
        organization=first, user=engineer, role=OrganizationRole.ENGINEER
    )
    client = APIClient()
    client.force_login(owner)
    select_organization(client, first)
    return {
        "client": client,
        "owner": owner,
        "engineer": engineer,
        "first": first,
        "second": second,
    }


@pytest.mark.django_db
def test_catalog_is_tenant_scoped_and_component_identity_is_normalized(workspace):
    client = workspace["client"]
    first = workspace["first"]
    second = workspace["second"]
    response = client.post(
        catalog_url(first),
        {
            "name": "Siłownik",
            "manufacturer_name": "ACME",
            "manufacturer_part_number": "AX-10",
            "category_name": "Napędy",
            "unit_symbol": "szt.",
            "technical_parameters": {"skok_mm": 100},
            "document_links": [{"title": "Karta", "url": "https://example.com/datasheet.pdf"}],
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    component_id = response.json()["id"]
    assert AuditLog.objects.filter(
        action="catalog.organization_component.created", organization=first
    ).exists()
    duplicate = client.post(
        catalog_url(first),
        {
            "name": "Inny opis",
            "manufacturer_name": "acme",
            "manufacturer_part_number": "ax-10",
        },
        format="json",
    )
    assert duplicate.status_code == 409

    update = client.patch(
        catalog_url(first) + f"{component_id}/", {"description": "Edycja"}, format="json"
    )
    assert update.status_code == 200
    assert update.json()["document_links"] == [
        {"title": "Karta", "url": "https://example.com/datasheet.pdf"}
    ]
    assert AuditLog.objects.filter(
        action="catalog.organization_component.updated", organization=first
    ).exists()

    assert client.get(catalog_url(first)).json()["components"][0]["id"] == component_id
    archived = client.post(catalog_url(first) + f"{component_id}/archive/", {}, format="json")
    assert archived.status_code == 200
    assert client.get(catalog_url(first)).json()["components"] == []
    assert AuditLog.objects.filter(
        action="catalog.organization_component.archived", organization=first
    ).exists()
    select_organization(client, second)
    assert client.get(catalog_url(second)).json()["components"] == []
    assert client.get(catalog_url(first)).status_code == 403
    assert (
        client.patch(
            catalog_url(second) + f"{component_id}/", {"name": "Leak"}, format="json"
        ).status_code
        == 404
    )


@pytest.mark.django_db
def test_viewer_can_read_but_cannot_change_catalog(workspace):
    organization = workspace["first"]
    owner_client = workspace["client"]
    member = workspace["engineer"]
    membership = OrganizationMembership.objects.get(organization=organization, user=member)
    membership.role = "viewer"
    membership.save(update_fields=["role"])
    client = APIClient()
    client.force_login(member)
    select_organization(client, organization)
    assert client.get(catalog_url(organization)).status_code == 200
    assert (
        client.post(catalog_url(organization), {"name": "No access"}, format="json").status_code
        == 403
    )
    created = owner_client.post(catalog_url(organization), {"name": "Bezpieczny"}, format="json")
    assert created.status_code == 201
    assert OrganizationComponent.objects.filter(organization=organization).count() == 1


@pytest.mark.django_db
def test_catalog_rejects_non_https_document_links(workspace):
    for url in ("http://127.0.0.1/admin", "https://user:pass@example.com/file", "https://"):
        response = workspace["client"].post(
            catalog_url(workspace["first"]),
            {
                "name": "Silnik",
                "document_links": [{"title": "Dokument", "url": url}],
            },
            format="json",
        )
        assert response.status_code == 400
