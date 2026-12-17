from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from catalog_costs.models import Component, FolderComponent, PriceHistory, StockMovement
from organizations.models import Organization, OrganizationMembership
from projects.models import Folder, Project, ProjectMembership
from users.models import User


@pytest.fixture
def catalog_workspace(db):
    owner = User.objects.create_user(
        email="owner@example.com", password="a-strong-password", is_active=True
    )
    organization = Organization.objects.create(name="Zakład", slug="zaklad")
    OrganizationMembership.objects.create(
        organization=organization, user=owner, role=OrganizationMembership.Role.OWNER
    )
    project = Project.objects.create(
        organization=organization, name="Modernizacja", created_by=owner
    )
    folder = Folder.objects.create(
        organization=organization, project=project, name="Mechanika", created_by=owner
    )
    client = active_client(owner, organization)
    return owner, organization, project, folder, client


def active_client(user, organization):
    client = APIClient()
    client.force_authenticate(user)
    session = client.session
    session["active_organization_id"] = str(organization.id)
    session.save()
    return client


def create_component(client, *, name="Silnik", **overrides):
    return client.post(
        "/api/v1/components/",
        {"name": name, "currency": "PLN", **overrides},
        format="json",
    )


@pytest.mark.django_db
def test_permanent_component_deletion_preserves_active_project_rows(catalog_workspace):
    _owner, organization, _project, folder, client = catalog_workspace
    component = create_component(
        client, default_unit_price="10", initial_stock_quantity=4
    ).json()
    url = f"/api/v1/components/{component['id']}/"
    row = client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": component["id"], "quantity": "1", "unit": "szt.", "from_stock": True},
        format="json",
    ).json()
    assert client.delete(url).status_code == 400
    assert Component.objects.filter(id=component["id"], organization=organization).exists()
    assert client.delete(f"/api/v1/folder-components/{row['id']}/").status_code == 204
    assert client.delete(url).status_code == 204
    assert not Component.objects.filter(id=component["id"]).exists()
    assert not FolderComponent.objects.filter(id=row["id"]).exists()
    assert not PriceHistory.objects.filter(component_id=component["id"]).exists()
    assert not StockMovement.objects.filter(component_id=component["id"]).exists()


@pytest.mark.django_db
def test_new_component_can_have_audited_initial_stock(catalog_workspace):
    owner, organization, _project, _folder, client = catalog_workspace
    response = create_component(client, initial_stock_quantity=12)
    assert response.status_code == 201
    assert response.json()["stock_quantity"] == 12
    component = Component.objects.get(id=response.json()["id"])
    movement = StockMovement.objects.get(component=component)
    assert movement.organization == organization
    assert movement.actor == owner
    assert (movement.delta, movement.previous_quantity, movement.new_quantity) == (12, 0, 12)
    assert create_component(client, initial_stock_quantity=-1).status_code == 400
    assert create_component(client, initial_stock_quantity=1.5).status_code == 400
    default = create_component(client, name="Czujnik")
    assert default.json()["stock_quantity"] == 0
    assert not StockMovement.objects.filter(component_id=default.json()["id"]).exists()


@pytest.mark.django_db
def test_project_stock_source_tracks_quantity_and_returns_on_removal(catalog_workspace):
    _owner, organization, _project, folder, client = catalog_workspace
    component = Component.objects.create(
        organization=organization, name="Silnik", currency="PLN", stock_quantity=5
    )
    url = f"/api/v1/folders/{folder.id}/components/"
    payload = {
        "component_id": str(component.id), "quantity": "3", "unit": "szt.", "from_stock": True
    }
    assert client.post(url, {**payload, "quantity": "1.5"}, format="json").status_code == 400
    assert client.post(url, {**payload, "quantity": "6"}, format="json").status_code == 400
    assert not FolderComponent.objects.exists()
    response = client.post(url, payload, format="json")
    assert response.status_code == 201
    assert response.json()["from_stock"] is True
    row_url = f"/api/v1/folder-components/{response.json()['id']}/"
    component.refresh_from_db()
    assert component.stock_quantity == 2
    assert client.patch(row_url, {"quantity": "6"}, format="json").status_code == 400
    assert client.patch(row_url, {"quantity": "2"}, format="json").status_code == 200
    component.refresh_from_db()
    assert component.stock_quantity == 3
    assert client.delete(row_url).status_code == 204
    assert client.delete(row_url).status_code == 204
    component.refresh_from_db()
    assert component.stock_quantity == 5
    movements = StockMovement.objects.filter(component=component).values_list("delta", flat=True)
    assert list(movements) == [2, 1, -3]


@pytest.mark.django_db
def test_other_project_source_does_not_change_stock(catalog_workspace):
    _owner, organization, _project, folder, client = catalog_workspace
    component = Component.objects.create(
        organization=organization, name="Czujnik", currency="PLN", stock_quantity=5
    )
    response = client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": str(component.id), "quantity": "2.5", "unit": "m", "from_stock": False},
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["from_stock"] is False
    component.refresh_from_db()
    assert component.stock_quantity == 5
    assert not StockMovement.objects.filter(component=component).exists()


@pytest.mark.django_db
def test_catalog_default_price_is_snapshotted_and_costs_use_decimal(catalog_workspace):
    owner, organization, _project, folder, client = catalog_workspace
    component_response = create_component(
        client,
        default_unit_price="12.3456",
        tax_basis="net",
        manufacturer="ACME",
        part_number="M-10",
        product_url="https://example.com/product",
        photo_url="https://example.com/image.jpg",
        documentation_url="https://example.com/manual.pdf",
    )
    assert component_response.status_code == 201
    component_id = component_response.json()["id"]
    row_response = client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": component_id, "quantity": "2.5", "unit": "szt."},
        format="json",
    )
    assert row_response.status_code == 201
    row_id = row_response.json()["id"]
    assert row_response.json()["unit_price"] == "12.3456"
    assert row_response.json()["amount"] == "30.86400000"

    changed = client.patch(
        f"/api/v1/components/{component_id}/",
        {"default_unit_price": "20.0000"},
        format="json",
    )
    assert changed.status_code == 200
    row = FolderComponent.objects.get(pk=row_id)
    # PostgreSQL DecimalField values remain decimal and the API response is not a float.
    assert str(row.unit_price) == "12.3456"

    updated_row = client.patch(
        f"/api/v1/folder-components/{row_id}/",
        {"unit_price": "10.0000", "currency": "EUR", "tax_basis": "gross"},
        format="json",
    )
    assert updated_row.status_code == 200
    response = client.get(f"/api/v1/folders/{folder.id}/components/")
    assert response.status_code == 200
    assert response.json()["totals"] == [
        {
            "currency": "EUR",
            "tax_basis": "gross",
            "unit": "szt.",
            "amount": "25.00000000",
            "priced_count": 1,
            "missing_price_count": 0,
        }
    ]
    row_history = client.get(f"/api/v1/folder-components/{row_id}/price-history/")
    assert len(row_history.json()["history"]) == 2
    component_history = client.get(f"/api/v1/components/{component_id}/price-history/")
    assert len(component_history.json()["history"]) == 2
    assert PriceHistory.objects.filter(organization=organization).count() == 4


@pytest.mark.django_db
def test_unknown_prices_stay_null_and_incomparable_groups_are_not_combined(catalog_workspace):
    _owner, _organization, _project, folder, client = catalog_workspace
    unknown = create_component(client, name="Cena nieznana", tax_basis="unknown").json()
    unknown_row = client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": unknown["id"], "quantity": "3", "unit": "szt."},
        format="json",
    )
    assert unknown_row.status_code == 201
    assert unknown_row.json()["unit_price"] is None
    assert unknown_row.json()["amount"] is None

    net = create_component(client, name="Netto", default_unit_price="10.00", tax_basis="net").json()
    gross = create_component(
        client, name="Brutto", default_unit_price="10.00", tax_basis="gross"
    ).json()
    for component in (net, gross):
        result = client.post(
            f"/api/v1/folders/{folder.id}/components/",
            {"component_id": component["id"], "quantity": "1", "unit": "szt."},
            format="json",
        )
        assert result.status_code == 201

    totals = client.get(f"/api/v1/folders/{folder.id}/components/").json()["totals"]
    by_basis = {entry["tax_basis"]: entry for entry in totals}
    assert set(by_basis) == {"unknown", "net", "gross"}
    assert by_basis["unknown"]["amount"] is None
    assert by_basis["unknown"]["missing_price_count"] == 1
    assert by_basis["net"]["amount"] == "10.00000000"
    assert by_basis["gross"]["amount"] == "10.00000000"

    package = create_component(
        client, name="Netto opakowanie", default_unit_price="10.00", tax_basis="net"
    ).json()
    other_unit = client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": package["id"], "quantity": "2", "unit": "opak."},
        format="json",
    )
    assert other_unit.status_code == 201
    unit_groups = [
        entry
        for entry in client.get(f"/api/v1/folders/{folder.id}/components/").json()["totals"]
        if entry["tax_basis"] == "net"
    ]
    assert {(entry["unit"], entry["amount"]) for entry in unit_groups} == {
        ("szt.", "10.00000000"),
        ("opak.", "20.00000000"),
    }


@pytest.mark.django_db
def test_archived_catalog_and_folder_rows_are_excluded_but_history_is_retained(catalog_workspace):
    _owner, _organization, _project, folder, client = catalog_workspace
    component = create_component(client, default_unit_price="5.0000").json()
    row = client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": component["id"], "quantity": "2", "unit": "szt."},
        format="json",
    ).json()
    row_id = row["id"]
    history_id = PriceHistory.objects.get(folder_component_id=row_id).id

    archived_component = client.post(
        f"/api/v1/components/{component['id']}/archive/", {"archived": True}, format="json"
    )
    assert archived_component.status_code == 200
    assert client.get("/api/v1/components/").json()["components"] == []
    cannot_add = client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": component["id"], "quantity": "1", "unit": "szt."},
        format="json",
    )
    assert cannot_add.status_code == 400

    removed = client.delete(f"/api/v1/folder-components/{row_id}/")
    assert removed.status_code == 204
    result = client.get(f"/api/v1/folders/{folder.id}/components/").json()
    assert result["components"] == []
    assert result["totals"] == []
    assert PriceHistory.objects.filter(pk=history_id).exists()


@pytest.mark.django_db
def test_catalog_and_folder_rows_enforce_roles_and_tenant_scope(catalog_workspace):
    owner, organization, project, folder, owner_client = catalog_workspace
    component = create_component(owner_client, default_unit_price="3.0000").json()
    row = owner_client.post(
        f"/api/v1/folders/{folder.id}/components/",
        {"component_id": component["id"], "quantity": "1", "unit": "szt."},
        format="json",
    ).json()
    editor = User.objects.create_user(
        email="editor@example.com", password="a-strong-password", is_active=True
    )
    OrganizationMembership.objects.create(
        organization=organization, user=editor, role=OrganizationMembership.Role.EDITOR
    )
    ProjectMembership.objects.create(organization=organization, project=project, user=editor)
    editor_client = active_client(editor, organization)
    assert (
        editor_client.patch(
            f"/api/v1/folder-components/{row['id']}/", {"quantity": "2"}, format="json"
        ).status_code
        == 200
    )
    assert create_component(editor_client, name="Globalny zapis").status_code == 403
    assert editor_client.delete(f"/api/v1/components/{component['id']}/").status_code == 403

    foreign_user = User.objects.create_user(
        email="foreign@example.com", password="a-strong-password", is_active=True
    )
    foreign_org = Organization.objects.create(name="Inna firma", slug="inna-firma")
    OrganizationMembership.objects.create(
        organization=foreign_org, user=foreign_user, role=OrganizationMembership.Role.OWNER
    )
    foreign_client = active_client(foreign_user, foreign_org)
    assert foreign_client.get(f"/api/v1/components/{component['id']}/").status_code == 404
    assert foreign_client.delete(f"/api/v1/components/{component['id']}/").status_code == 404
    assert (
        foreign_client.patch(
            f"/api/v1/folder-components/{row['id']}/", {"quantity": "9"}, format="json"
        ).status_code
        == 404
    )


@pytest.mark.django_db
def test_warehouse_reports_are_scoped_and_audit_requires_admin(catalog_workspace, monkeypatch):
    from catalog_costs.application import reports

    owner, organization, _project, _folder, client = catalog_workspace
    own = Component.objects.create(organization=organization, name="Silnik Łódź", currency="PLN")
    other = Organization.objects.create(name="Inna firma", slug="inna")
    foreign = Component.objects.create(organization=other, name="Obca część", currency="PLN")
    adjustment = client.post(
        f"/api/v1/components/warehouse/{own.warehouse_number}/stock/",
        {"delta": 4, "request_id": str(uuid4())},
        format="json",
    )
    assert adjustment.status_code == 200

    captured = []
    original = reports._table_pdf

    def capture_rows(title, company, headers, rows, widths, *args):
        rows = list(rows)
        captured.extend(rows)
        return original(title, company, headers, rows, widths, *args)

    monkeypatch.setattr(reports, "_table_pdf", capture_rows)
    for report in ("inventory", "audit", "labels"):
        response = client.get(f"/api/v1/components/warehouse/reports/{report}/")
        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"
        assert b"".join(response.streaming_content).startswith(b"%PDF-")
    assert any("Silnik Łódź" in row for row in captured)
    assert all("Obca część" not in row and foreign.warehouse_number not in row for row in captured)

    observer = User.objects.create_user(email="observer@example.com", password="a-strong-password")
    OrganizationMembership.objects.create(
        organization=organization, user=observer, role=OrganizationMembership.Role.OBSERVER
    )
    observer_client = active_client(observer, organization)
    assert observer_client.get("/api/v1/components/warehouse/reports/audit/").status_code == 403
    assert observer_client.get("/api/v1/components/warehouse/reports/inventory/").status_code == 200
