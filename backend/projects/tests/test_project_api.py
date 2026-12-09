from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import UUID

import pytest
from django.db import close_old_connections
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditLog
from identity.models import OrganizationMembership, OrganizationRole
from organizations.models import Organization
from projects.models import MachineNode, NodeTemplate, Project, ProjectMembership, ProjectRole
from projects.services import InvalidProjectOperation, update_machine_node
from users.models import User


@pytest.fixture
def workspace(db):
    owner = User.objects.create_superuser(
        email="owner@example.com", password="StrongPass!234", first_name="Owner"
    )
    engineer = User.objects.create_user(
        email="engineer@example.com",
        password="StrongPass!234",
        first_name="Engineer",
        email_verified_at=timezone.now(),
    )
    outside_user = User.objects.create_user(
        email="outside@example.com", password="StrongPass!234", first_name="Outside"
    )
    first = Organization.objects.create(name="First", slug="first")
    second = Organization.objects.create(name="Second", slug="second")
    OrganizationMembership.objects.create(
        organization=first, user=owner, role=OrganizationRole.OWNER
    )
    OrganizationMembership.objects.create(
        organization=second, user=owner, role=OrganizationRole.OWNER
    )
    OrganizationMembership.objects.create(
        organization=first, user=engineer, role=OrganizationRole.ENGINEER
    )
    OrganizationMembership.objects.create(
        organization=second, user=outside_user, role=OrganizationRole.ENGINEER
    )
    client = APIClient()
    client.force_login(owner)
    session = client.session
    session["active_organization_id"] = str(first.pk)
    session.save()
    return {
        "owner": owner,
        "engineer": engineer,
        "outside_user": outside_user,
        "first": first,
        "second": second,
        "client": client,
    }


def project_url(organization, suffix=""):
    return f"/api/v1/organizations/{organization.pk}/projects/{suffix}"


def create_project(client, organization, code="MC-01", name="Test project"):
    response = client.post(
        project_url(organization),
        {"code": code, "name": name},
        format="json",
    )
    assert response.status_code == 201, response.content
    return response.json()


def create_node(client, organization, project_id, *, kind, name, parent_id=None):
    response = client.post(
        project_url(organization, f"{project_id}/nodes/"),
        {"kind": kind, "name": name, "parent_id": parent_id},
        format="json",
    )
    assert response.status_code == 201, response.content
    return response.json()


def select_organization(client, organization):
    session = client.session
    session["active_organization_id"] = str(organization.pk)
    session.save()


@pytest.mark.django_db
def test_project_create_is_organization_scoped_and_audited(workspace):
    client = workspace["client"]
    first = workspace["first"]
    second = workspace["second"]
    project = create_project(client, first, code="mc-2026-01")

    assert project["code"] == "MC-2026-01"
    assert ProjectMembership.objects.get(project_id=project["id"]).role == ProjectRole.MANAGER
    assert AuditLog.objects.filter(action="project.created", organization=first).exists()

    duplicate = client.post(
        project_url(first), {"code": "MC-2026-01", "name": "Duplicate"}, format="json"
    )
    assert duplicate.status_code == 409

    other_project = create_project(client, first, code="MC-02")
    assert client.get(project_url(first, f"{other_project['id']}/")).status_code == 200
    select_organization(client, second)
    assert client.get(project_url(second, f"{project['id']}/")).status_code == 404
    assert client.get(project_url(first, f"{project['id']}/")).status_code == 403


@pytest.mark.django_db
def test_project_visibility_and_roles_are_enforced(workspace):
    client = workspace["client"]
    organization = workspace["first"]
    engineer = workspace["engineer"]
    project = create_project(client, organization)

    engineer_client = APIClient()
    engineer_client.force_login(engineer)
    select_organization(engineer_client, organization)
    detail_url = project_url(organization, f"{project['id']}/")
    nodes_url = project_url(organization, f"{project['id']}/nodes/")
    unassigned = engineer_client.get(detail_url)
    assert unassigned.status_code == 404, unassigned.content

    assigned = client.post(
        project_url(organization, f"{project['id']}/members/"),
        {"user_id": engineer.pk, "role": "viewer"},
        format="json",
    )
    assert assigned.status_code == 201
    assert engineer_client.get(detail_url).status_code == 200
    assert engineer_client.get(nodes_url).status_code == 200
    assert engineer_client.patch(
        detail_url, {"expected_version": 1, "name": "Unauthorized"}, format="json"
    ).status_code == 403
    assert engineer_client.post(
        nodes_url, {"kind": "machine", "name": "Unauthorized"}, format="json"
    ).status_code == 403


@pytest.mark.django_db
def test_project_member_must_be_an_active_member_of_the_same_organization(workspace):
    client = workspace["client"]
    organization = workspace["first"]
    project = create_project(client, organization)
    response = client.post(
        project_url(organization, f"{project['id']}/members/"),
        {"user_id": workspace["outside_user"].pk, "role": "engineer"},
        format="json",
    )

    assert response.status_code == 400
    assert not ProjectMembership.objects.filter(
        project_id=project["id"], user=workspace["outside_user"]
    ).exists()


@pytest.mark.django_db
def test_tree_parent_rules_moves_cycles_and_cross_project_links(workspace):
    client = workspace["client"]
    organization = workspace["first"]
    project = create_project(client, organization)
    machine = create_node(client, organization, project["id"], kind="machine", name="M1")
    assembly_a = create_node(
        client, organization, project["id"], kind="assembly", name="A1", parent_id=machine["id"]
    )
    assembly_b = create_node(
        client, organization, project["id"], kind="assembly", name="A2", parent_id=machine["id"]
    )
    subassembly = create_node(
        client,
        organization,
        project["id"],
        kind="subassembly",
        name="S1",
        parent_id=assembly_a["id"],
    )
    component = create_node(
        client,
        organization,
        project["id"],
        kind="component",
        name="C1",
        parent_id=subassembly["id"],
    )

    moved = client.patch(
        project_url(organization, f"{project['id']}/nodes/{subassembly['id']}/"),
        {"parent_id": assembly_b["id"]},
        format="json",
    )
    assert moved.status_code == 200, moved.content
    assert moved.json()["parent_id"] == assembly_b["id"]

    cycle = client.patch(
        project_url(organization, f"{project['id']}/nodes/{machine['id']}/"),
        {"parent_id": component["id"]},
        format="json",
    )
    assert cycle.status_code == 400

    invalid_root = client.post(
        project_url(organization, f"{project['id']}/nodes/"),
        {"kind": "assembly", "name": "No parent"},
        format="json",
    )
    assert invalid_root.status_code == 400

    other_project = create_project(client, organization, code="MC-02")
    other_machine = create_node(
        client, organization, other_project["id"], kind="machine", name="M2"
    )
    cross_project = client.post(
        project_url(organization, f"{project['id']}/nodes/"),
        {"kind": "assembly", "name": "Wrong parent", "parent_id": other_machine["id"]},
        format="json",
    )
    assert cross_project.status_code == 400
    assert MachineNode.objects.filter(project_id=project["id"], is_archived=False).count() == 5


@pytest.mark.django_db
def test_subtree_archive_and_node_template_reuse(workspace):
    client = workspace["client"]
    organization = workspace["first"]
    project = create_project(client, organization)
    machine = create_node(client, organization, project["id"], kind="machine", name="M1")
    assembly = create_node(
        client, organization, project["id"], kind="assembly", name="A1", parent_id=machine["id"]
    )
    subassembly = create_node(
        client,
        organization,
        project["id"],
        kind="subassembly",
        name="S1",
        parent_id=assembly["id"],
    )
    create_node(
        client,
        organization,
        project["id"],
        kind="component",
        name="C1",
        parent_id=subassembly["id"],
    )
    template_response = client.post(
        project_url(organization, f"{project['id']}/node-templates/"),
        {"node_id": assembly["id"], "name": "Zespół standardowy"},
        format="json",
    )
    assert template_response.status_code == 201, template_response.content
    template = template_response.json()
    assert template["node_count"] == 3
    assert template["root_kind"] == "assembly"

    another_machine = create_node(
        client, organization, project["id"], kind="machine", name="M2"
    )
    applied = client.post(
        project_url(organization, f"{project['id']}/node-templates/{template['id']}/apply/"),
        {"parent_id": another_machine["id"]},
        format="json",
    )
    assert applied.status_code == 200, applied.content
    copied = applied.json()
    assert len(copied) == 3
    assert len({node["id"] for node in copied}) == 3
    assert copied[0]["parent_id"] == another_machine["id"]
    assert AuditLog.objects.filter(action="machine_node.template_applied").exists()

    archived = client.post(
        project_url(organization, f"{project['id']}/nodes/{assembly['id']}/archive/"),
        {},
        format="json",
    )
    assert archived.status_code == 200
    assert archived.json()["archived_count"] == 3
    assert MachineNode.objects.filter(
        id__in=[assembly["id"], subassembly["id"]], is_archived=True
    ).count() == 2
    assert AuditLog.objects.filter(action="machine_node.subtree_archived").exists()


@pytest.mark.django_db
def test_project_optimistic_version_archive_and_last_manager_protection(workspace):
    client = workspace["client"]
    organization = workspace["first"]
    project = create_project(client, organization)
    detail_url = project_url(organization, f"{project['id']}/")

    updated = client.patch(
        detail_url,
        {"expected_version": 1, "name": "Renamed project"},
        format="json",
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2

    stale = client.patch(
        detail_url,
        {"expected_version": 1, "name": "Stale update"},
        format="json",
    )
    assert stale.status_code == 409

    manager = ProjectMembership.objects.get(project_id=project["id"], role=ProjectRole.MANAGER)
    last_manager = client.delete(
        project_url(organization, f"{project['id']}/members/{manager.pk}/")
    )
    assert last_manager.status_code == 409

    archived = client.post(
        project_url(organization, f"{project['id']}/archive/"),
        {"expected_version": 2},
        format="json",
    )
    assert archived.status_code == 200
    assert archived.json()["archived_at"] is not None
    assert client.get(detail_url).status_code == 404
    assert Project.objects.get(pk=project["id"]).archived_at is not None
    assert AuditLog.objects.filter(action="project.archived").exists()


@pytest.mark.django_db
def test_project_creation_rolls_back_if_audit_write_fails(workspace):
    client = workspace["client"]
    organization = workspace["first"]

    with patch("projects.services.record_audit", side_effect=RuntimeError("audit unavailable")):
        with pytest.raises(RuntimeError, match="audit unavailable"):
            client.post(
                project_url(organization),
                {"code": "ROLLBACK", "name": "Must roll back"},
                format="json",
            )

    assert not Project.objects.filter(organization=organization, code="ROLLBACK").exists()


@pytest.mark.django_db
def test_corrupt_template_fails_without_partial_nodes(workspace):
    client = workspace["client"]
    organization = workspace["first"]
    project = create_project(client, organization)
    machine = create_node(client, organization, project["id"], kind="machine", name="M1")
    template = NodeTemplate.objects.create(
        organization=organization,
        name="Invalid template",
        structure=[
            {
                "parent_index": None,
                "kind": "assembly",
                "name": "A1",
                "technical_tag": "",
                "quantity": "1",
                "unit": "",
                "sort_order": 0,
            },
            {
                "parent_index": 0,
                "kind": "component",
                "name": "Invalid direct component",
                "technical_tag": "",
                "quantity": "1",
                "unit": "",
                "sort_order": 0,
            },
        ],
    )

    response = client.post(
        project_url(organization, f"{project['id']}/node-templates/{template.pk}/apply/"),
        {"parent_id": machine["id"]},
        format="json",
    )

    assert response.status_code == 400
    assert MachineNode.objects.filter(project_id=project["id"]).count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_opposing_moves_cannot_create_a_cycle(workspace):
    organization = workspace["first"]
    owner = workspace["owner"]
    project_data = create_project(workspace["client"], organization)
    client = workspace["client"]
    machine = create_node(
        client, organization, project_data["id"], kind="machine", name="M1"
    )
    assembly = create_node(
        client,
        organization,
        project_data["id"],
        kind="assembly",
        name="A1",
        parent_id=machine["id"],
    )
    subassembly_a = create_node(
        client,
        organization,
        project_data["id"],
        kind="subassembly",
        name="S1",
        parent_id=assembly["id"],
    )
    subassembly_b = create_node(
        client,
        organization,
        project_data["id"],
        kind="subassembly",
        name="S2",
        parent_id=subassembly_a["id"],
    )
    barrier = Barrier(2)

    def move(node_id, parent_id):
        close_old_connections()
        try:
            barrier.wait(timeout=5)
            update_machine_node(
                node_id=UUID(node_id),
                project=Project.objects.get(pk=project_data["id"]),
                organization=organization,
                actor=owner,
                values={"parent_id": UUID(parent_id)},
            )
            return "moved"
        except InvalidProjectOperation:
            return "rejected"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda args: move(*args),
                [
                    (subassembly_a["id"], subassembly_b["id"]),
                    (subassembly_b["id"], subassembly_a["id"]),
                ],
            )
        )

    assert sorted(results) == ["moved", "rejected"]
    first = MachineNode.objects.get(pk=subassembly_a["id"])
    second = MachineNode.objects.get(pk=subassembly_b["id"])
    assert not (first.parent_id == second.pk and second.parent_id == first.pk)
