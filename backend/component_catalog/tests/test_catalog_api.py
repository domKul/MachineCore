import pytest
from django.contrib import admin
from django.test import RequestFactory
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditLog
from component_catalog.models import (
    Component,
    ComponentCategory,
    Manufacturer,
    OrganizationComponent,
    Unit,
)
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
    archived_duplicate = client.post(
        catalog_url(first),
        {
            "name": "Nowy wpis",
            "manufacturer_name": " ACME ",
            "manufacturer_part_number": " ax-10 ",
        },
        format="json",
    )
    assert archived_duplicate.status_code == 409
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


@pytest.mark.django_db
def test_catalog_identity_requires_manufacturer_and_mpn(workspace):
    client = workspace["client"]
    organization = workspace["first"]
    for data in (
        {"name": "Bez MPN", "manufacturer_name": "ACME"},
        {"name": "Bez producenta", "manufacturer_part_number": "AX-10"},
        {"name": "Bez identyfikatora"},
    ):
        for suffix in (" A", " B"):
            response = client.post(
                catalog_url(organization), {**data, "name": data["name"] + suffix}, format="json"
            )
            assert response.status_code == 201, response.content


@pytest.mark.django_db
def test_shared_component_reuse_keeps_private_records_independent(workspace):
    manufacturer = Manufacturer.objects.create(name="Global ACME")
    category = ComponentCategory.objects.create(name="Global Napędy")
    unit = Unit.objects.create(symbol="global-szt.", name="sztuka")
    shared = Component.objects.create(
        name="Siłownik referencyjny",
        manufacturer=manufacturer,
        manufacturer_part_number="GLOBAL-AX-1",
        category=category,
        unit=unit,
        technical_parameters={"skok_mm": 100},
        product_url="https://example.com/product",
    )
    client = workspace["client"]
    first = workspace["first"]
    second = workspace["second"]

    shared_listing = client.get(catalog_url(first)).json()["shared_components"]
    assert [row["id"] for row in shared_listing] == [str(shared.pk)]

    first_create = client.post(
        catalog_url(first),
        {
            "reference_component": str(shared.pk),
            "name": "Siłownik — zakład A",
            "private_notes": "Dane A",
            "technical_parameters": {"skok_mm": 120},
        },
        format="json",
    )
    assert first_create.status_code == 201, first_create.content
    select_organization(client, second)
    second_create = client.post(
        catalog_url(second),
        {
            "reference_component": str(shared.pk),
            "name": "Siłownik — zakład B",
            "private_notes": "Dane B",
        },
        format="json",
    )
    assert second_create.status_code == 201, second_create.content
    assert first_create.json()["manufacturer_part_number"] == "GLOBAL-AX-1"
    assert first_create.json()["technical_parameters"] == {"skok_mm": 120}
    assert second_create.json()["technical_parameters"] == {"skok_mm": 100}
    assert second_create.json()["private_notes"] == "Dane B"
    assert OrganizationComponent.objects.filter(organization=first).count() == 1
    assert OrganizationComponent.objects.filter(organization=second).count() == 1
    shared.refresh_from_db()
    assert shared.technical_parameters == {"skok_mm": 100}
    assert not {
        "quantity",
        "tag",
        "price",
        "historical_cost",
    }.intersection(field.name for field in OrganizationComponent._meta.get_fields())


@pytest.mark.django_db
def test_platform_reference_admin_mutations_are_audited(workspace):
    request = RequestFactory().post("/admin/component_catalog/manufacturer/add/")
    request.user = workspace["owner"]
    manufacturer = Manufacturer(name="Audited Manufacturer")
    manufacturer_id = manufacturer.pk
    model_admin = admin.site._registry[Manufacturer]

    model_admin.save_model(request, manufacturer, form=None, change=False)
    manufacturer.website_url = "https://example.com"
    model_admin.save_model(request, manufacturer, form=None, change=True)
    model_admin.delete_model(request, manufacturer)

    events = AuditLog.objects.filter(target_id=str(manufacturer_id)).order_by("action")
    assert list(events.values_list("action", flat=True)) == [
        "catalog.manufacturer.created",
        "catalog.manufacturer.deleted",
        "catalog.manufacturer.updated",
    ]
    assert all(event.organization is None for event in events)

    bulk_manufacturer = Manufacturer.objects.create(name="Bulk Audited Manufacturer")
    model_admin.delete_queryset(
        request, Manufacturer.objects.filter(pk=bulk_manufacturer.pk)
    )
    assert AuditLog.objects.filter(
        action="catalog.manufacturer.deleted", target_id=str(bulk_manufacturer.pk)
    ).exists()
