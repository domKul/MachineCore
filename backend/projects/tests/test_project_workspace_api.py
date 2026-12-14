import pytest
from rest_framework.test import APIClient

from organizations.models import Organization, OrganizationMembership
from projects.models import Folder, MapNodePosition, Project, ProjectMembership, Task
from users.models import User


@pytest.fixture
def owner_workspace(db):
    owner = User.objects.create_user(
        email="owner@example.com", password="a-strong-password", is_active=True
    )
    organization = Organization.objects.create(name="Fabryka", slug="fabryka")
    OrganizationMembership.objects.create(
        organization=organization, user=owner, role=OrganizationMembership.Role.OWNER
    )
    return owner, organization


def authenticated_client(user, organization):
    client = APIClient()
    client.force_authenticate(user)
    session = client.session
    session["active_organization_id"] = str(organization.id)
    session.save()
    return client


def create_project(client, name="Modernizacja", folders=None):
    return client.post(
        "/api/v1/projects/",
        {
            "name": name,
            "description": "Projekt testowy",
            "folders": folders or [],
        },
        format="json",
    )


@pytest.mark.django_db
def test_project_with_any_number_of_folders_is_atomic_and_persists_map_nodes(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)

    response = create_project(
        client,
        folders=[
            {"name": "Przygotowanie", "description": "Zakres"},
            {"name": "Mechanika", "description": ""},
            {"name": "Automatyka", "description": "Sterowanie"},
        ],
    )

    assert response.status_code == 201
    payload = response.json()
    project = Project.objects.get(pk=payload["project"]["id"])
    assert project.folders.count() == 3
    assert payload["progress"] == {
        "tasks_completed": 0,
        "tasks_total": 0,
        "progress_percent": 0,
    }
    positions = MapNodePosition.objects.filter(project=project)
    assert positions.count() == 4
    assert positions.get(node_kind=MapNodePosition.NodeKind.PROJECT).x == 0

    failed = create_project(
        client,
        name="Niekompletny",
        folders=[{"name": "Poprawny"}, {"name": "   "}],
    )
    assert failed.status_code == 400
    assert not Project.objects.filter(name="Niekompletny").exists()


@pytest.mark.django_db
def test_project_creation_supports_nested_folders_and_positions(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    response = create_project(
        client,
        folders=[
            {"key": 10, "name": "Mechanika"},
            {"key": 11, "parent_key": 10, "name": "Napęd"},
            {"key": 12, "parent_key": 11, "name": "Silnik"},
        ],
    )
    assert response.status_code == 201
    project = Project.objects.get(pk=response.json()["project"]["id"])
    root = project.folders.get(name="Mechanika")
    child = project.folders.get(name="Napęd")
    grandchild = project.folders.get(name="Silnik")
    assert child.parent_folder_id == root.id
    assert grandchild.parent_folder_id == child.id
    assert MapNodePosition.objects.get(project=project, node_id=child.id).x == (
        MapNodePosition.objects.get(project=project, node_id=root.id).x + 350
    )


@pytest.mark.django_db
def test_folder_colors_are_saved_and_limited_to_the_palette(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    project_response = create_project(
        client,
        folders=[{"name": "Mechanika", "color": Folder.Color.PURPLE}],
    )
    assert project_response.status_code == 201
    project_id = project_response.json()["project"]["id"]
    folder = Project.objects.get(pk=project_id).folders.get()

    assert folder.color == Folder.Color.PURPLE
    assert project_response.json()["folders"][0]["color"] == Folder.Color.PURPLE

    created = client.post(
        f"/api/v1/projects/{project_id}/folders/",
        {"name": "Elektryka", "color": Folder.Color.AMBER},
        format="json",
    )
    assert created.status_code == 201
    created_id = created.json()["id"]
    assert created.json()["color"] == Folder.Color.AMBER

    updated = client.patch(
        f"/api/v1/projects/folders/{created_id}/",
        {"color": Folder.Color.TEAL},
        format="json",
    )
    assert updated.status_code == 200
    assert updated.json()["color"] == Folder.Color.TEAL
    assert Folder.objects.get(pk=created_id).color == Folder.Color.TEAL

    invalid = client.patch(
        f"/api/v1/projects/folders/{created_id}/",
        {"color": "url(javascript:alert(1))"},
        format="json",
    )
    assert invalid.status_code == 400


@pytest.mark.django_db
def test_folder_names_are_unique_case_insensitively_across_project_tree(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    project_response = create_project(
        client,
        folders=[
            {"key": 1, "name": "Mechanika"},
            {"key": 2, "parent_key": 1, "name": "Napęd"},
        ],
    )
    project_id = project_response.json()["project"]["id"]
    root = Project.objects.get(pk=project_id).folders.get(name="Mechanika")
    child = Project.objects.get(pk=project_id).folders.get(name="Napęd")

    duplicate_create = client.post(
        f"/api/v1/projects/{project_id}/folders/",
        {"name": " mechanika "},
        format="json",
    )
    duplicate_update = client.patch(
        f"/api/v1/projects/folders/{child.id}/",
        {"name": "MECHANIKA"},
        format="json",
    )
    duplicate_initial = create_project(
        client,
        name="Projekt z duplikatem",
        folders=[{"key": 1, "name": "Teczka"}, {"key": 2, "parent_key": 1, "name": "teczka"}],
    )
    same_name_other_project = create_project(
        client, name="Inny projekt", folders=[{"name": "Mechanika"}]
    )

    assert duplicate_create.status_code == 400
    assert duplicate_update.status_code == 400
    assert duplicate_initial.status_code == 400
    assert not Project.objects.filter(name="Projekt z duplikatem").exists()
    assert same_name_other_project.status_code == 201
    assert root.name == "Mechanika"


@pytest.mark.django_db
def test_folder_creation_scopes_parent_and_archives_descendants(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    project_id = create_project(client).json()["project"]["id"]
    root_response = client.post(
        f"/api/v1/projects/{project_id}/folders/", {"name": "Główna"}, format="json"
    )
    assert root_response.status_code == 201
    root_id = root_response.json()["id"]
    child_response = client.post(
        f"/api/v1/projects/{project_id}/folders/",
        {"name": "Podfolder", "parent_folder_id": root_id},
        format="json",
    )
    assert child_response.status_code == 201
    assert child_response.json()["parent_folder_id"] == root_id
    child_id = child_response.json()["id"]
    archived = client.post(
        f"/api/v1/projects/folders/{root_id}/archive/", {"archived": True}, format="json"
    )
    assert archived.status_code == 200
    assert Folder.objects.get(pk=root_id).is_archived
    assert Folder.objects.get(pk=child_id).is_archived
    restored = client.post(
        f"/api/v1/projects/folders/{root_id}/archive/", {"archived": False}, format="json"
    )
    assert restored.status_code == 200
    assert not Folder.objects.get(pk=child_id).is_archived


@pytest.mark.django_db
def test_folder_parent_must_be_in_the_same_active_project(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    first_id = create_project(client, "Pierwszy").json()["project"]["id"]
    second_id = create_project(client, "Drugi").json()["project"]["id"]
    parent = client.post(
        f"/api/v1/projects/{first_id}/folders/", {"name": "Rodzic"}, format="json"
    ).json()
    response = client.post(
        f"/api/v1/projects/{second_id}/folders/",
        {"name": "Obcy podfolder", "parent_folder_id": parent["id"]},
        format="json",
    )
    assert response.status_code == 404
    assert not Project.objects.get(pk=second_id).folders.exists()


@pytest.mark.django_db
def test_folder_order_requires_the_complete_active_set_and_persists(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    created = create_project(client, folders=[{"name": "Pierwszy"}, {"name": "Drugi"}])
    project_id = created.json()["project"]["id"]
    folders = list(Project.objects.get(pk=project_id).folders.order_by("sort_order"))

    invalid = client.post(
        f"/api/v1/projects/{project_id}/folders/reorder/",
        {"folder_ids": [str(folders[0].id)]},
        format="json",
    )
    assert invalid.status_code == 400

    reordered = client.post(
        f"/api/v1/projects/{project_id}/folders/reorder/",
        {"folder_ids": [str(folders[1].id), str(folders[0].id)]},
        format="json",
    )
    assert reordered.status_code == 200
    assert list(
        Project.objects.get(pk=project_id).folders.values_list("name", flat=True).order_by(
            "sort_order"
        )
    ) == ["Drugi", "Pierwszy"]


@pytest.mark.django_db
def test_progress_is_weighted_by_active_tasks_and_archived_folders_are_excluded(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    project_response = create_project(
        client,
        folders=[{"name": "Mały"}, {"name": "Duży"}, {"name": "Pusty"}],
    )
    project_id = project_response.json()["project"]["id"]
    folders = list(Project.objects.get(pk=project_id).folders.order_by("sort_order"))
    small, large, empty = folders
    Task.objects.create(
        organization=organization,
        project_id=project_id,
        folder=small,
        title="Jedno zadanie",
        is_completed=True,
        created_by=owner,
    )
    for index in range(9):
        Task.objects.create(
            organization=organization,
            project_id=project_id,
            folder=large,
            title=f"Zadanie {index}",
            is_completed=index < 4,
            created_by=owner,
        )
    Task.objects.create(
        organization=organization,
        project_id=project_id,
        folder=small,
        title="Nieaktywne",
        is_archived=True,
        created_by=owner,
    )

    response = client.get(f"/api/v1/projects/{project_id}/")

    assert response.status_code == 200
    body = response.json()
    assert body["progress"] == {
        "tasks_completed": 5,
        "tasks_total": 10,
        "progress_percent": 50,
    }
    folder_payloads = {folder["id"]: folder for folder in body["folders"]}
    assert folder_payloads[str(empty.id)]["progress_percent"] == 0
    assert folder_payloads[str(empty.id)]["tasks_total"] == 0
    assert [task["title"] for task in folder_payloads[str(small.id)]["tasks"]] == [
        "Jedno zadanie"
    ]
    assert len(folder_payloads[str(large.id)]["tasks"]) == 9

    archive = client.post(
        f"/api/v1/projects/folders/{large.id}/archive/",
        {"archived": True},
        format="json",
    )
    assert archive.status_code == 200
    updated = client.get(f"/api/v1/projects/{project_id}/").json()
    assert updated["progress"]["tasks_total"] == 1
    assert updated["progress"]["tasks_completed"] == 1
    assert str(large.id) not in {position["node_id"] for position in updated["map_positions"]}


@pytest.mark.django_db
def test_project_manager_and_editor_are_scoped_to_assigned_projects(owner_workspace):
    owner, organization = owner_workspace
    owner_client = authenticated_client(owner, organization)
    response = create_project(owner_client)
    project_id = response.json()["project"]["id"]
    project = Project.objects.get(pk=project_id)

    manager = User.objects.create_user(
        email="manager@example.com", password="a-strong-password", is_active=True
    )
    OrganizationMembership.objects.create(
        organization=organization,
        user=manager,
        role=OrganizationMembership.Role.PROJECT_MANAGER,
    )
    editor = User.objects.create_user(
        email="editor@example.com", password="a-strong-password", is_active=True
    )
    OrganizationMembership.objects.create(
        organization=organization,
        user=editor,
        role=OrganizationMembership.Role.EDITOR,
    )
    manager_client = authenticated_client(manager, organization)
    editor_client = authenticated_client(editor, organization)

    assert manager_client.get(f"/api/v1/projects/{project_id}/").status_code == 200
    denied = manager_client.post(
        f"/api/v1/projects/{project_id}/folders/", {"name": "Zablokowany"}, format="json"
    )
    assert denied.status_code == 403

    ProjectMembership.objects.create(
        organization=organization, project=project, user=manager
    )
    folder = Folder.objects.create(
        organization=organization,
        project=project,
        name="Przydzielony",
        created_by=owner,
    )
    ProjectMembership.objects.create(organization=organization, project=project, user=editor)

    managed_folder = manager_client.post(
        f"/api/v1/projects/{project_id}/folders/", {"name": "Nowy"}, format="json"
    )
    assert managed_folder.status_code == 201
    created_task = editor_client.post(
        f"/api/v1/projects/folders/{folder.id}/tasks/", {"title": "Kontrola"}, format="json"
    )
    assert created_task.status_code == 201
    denied_structure = editor_client.post(
        f"/api/v1/projects/{project_id}/folders/", {"name": "Struktura"}, format="json"
    )
    assert denied_structure.status_code == 403


@pytest.mark.django_db
def test_foreign_tenant_project_and_map_folder_ids_are_rejected(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    project = Project.objects.create(organization=organization, name="Własny", created_by=owner)
    folder = Folder.objects.create(
        organization=organization, project=project, name="Lokalny", created_by=owner
    )
    other_organization = Organization.objects.create(name="Inna", slug="inna")
    other_user = User.objects.create_user(
        email="other@example.com", password="a-strong-password", is_active=True
    )
    OrganizationMembership.objects.create(
        organization=other_organization,
        user=other_user,
        role=OrganizationMembership.Role.OWNER,
    )
    other_client = authenticated_client(other_user, other_organization)

    assert other_client.get(f"/api/v1/projects/{project.id}/").status_code == 404
    assert other_client.get(f"/api/v1/projects/{project.id}/folders/").status_code == 404

    foreign_folder = Folder.objects.create(
        organization=other_organization,
        project=Project.objects.create(
            organization=other_organization, name="Obcy", created_by=other_user
        ),
        name="Obcy folder",
        created_by=other_user,
    )
    response = client.put(
        f"/api/v1/projects/{project.id}/map-layout/",
        {
            "positions": [
                {
                    "node_kind": "folder",
                    "node_id": str(foreign_folder.id),
                    "x": 400,
                    "y": 20,
                }
            ]
        },
        format="json",
    )
    assert response.status_code == 400
    assert not MapNodePosition.objects.filter(project=project, node_id=folder.id).exists()
    assert not MapNodePosition.objects.filter(project=project, node_id=foreign_folder.id).exists()


@pytest.mark.django_db
def test_saved_map_positions_survive_a_new_request(owner_workspace):
    owner, organization = owner_workspace
    client = authenticated_client(owner, organization)
    created = create_project(client, folders=[{"name": "Elektryka"}])
    project_id = created.json()["project"]["id"]
    folder = Project.objects.get(pk=project_id).folders.get()

    response = client.put(
        f"/api/v1/projects/{project_id}/map-layout/",
        {
            "positions": [
                {
                    "node_kind": "project",
                    "node_id": project_id,
                    "x": 18,
                    "y": -24,
                },
                {
                    "node_kind": "folder",
                    "node_id": str(folder.id),
                    "x": 640,
                    "y": -88,
                },
            ]
        },
        format="json",
    )

    assert response.status_code == 200
    another_request = client.get(f"/api/v1/projects/{project_id}/map-layout/")
    assert another_request.status_code == 200
    positions = {item["node_id"]: item for item in another_request.json()}
    assert positions[project_id]["x"] == 18
    assert positions[str(folder.id)]["x"] == 640
