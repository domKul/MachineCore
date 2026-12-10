import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from files_notes.models import FileAsset, FileAttachment, Link, Note
from organizations.models import Organization, OrganizationMembership
from projects.models import Folder, Project, ProjectMembership, Task
from users.models import User


@pytest.fixture
def workspace(db, tmp_path):
    user = User.objects.create_user(
        email="owner@example.com", password="a-strong-password", is_active=True
    )
    organization = Organization.objects.create(name="Zakład", slug="zaklad")
    OrganizationMembership.objects.create(
        organization=organization, user=user, role=OrganizationMembership.Role.OWNER
    )
    project = Project.objects.create(
        organization=organization, name="Modernizacja", created_by=user
    )
    folder = Folder.objects.create(
        organization=organization, project=project, name="Mechanika", created_by=user
    )
    second_folder = Folder.objects.create(
        organization=organization, project=project, name="Elektryka", created_by=user
    )
    client = APIClient()
    client.force_authenticate(user)
    session = client.session
    session["active_organization_id"] = str(organization.id)
    session.save()
    return user, organization, project, folder, second_folder, client, tmp_path


def png_upload(name="diagram.png", content=b"\x89PNG\r\n\x1a\nlocal-image-content"):
    return SimpleUploadedFile(name, content, content_type="application/octet-stream")


@pytest.mark.django_db
def test_upload_download_preview_and_delete_are_private_and_retain_bytes(workspace):
    user, organization, _project, folder, _second, client, storage_root = workspace
    with override_settings(FILE_STORAGE_ROOT=storage_root):
        uploaded = client.post(
            f"/api/v1/folders/{folder.id}/files/",
            {"file": png_upload(name="../widok.png"), "description": "Schemat"},
            format="multipart",
        )
        assert uploaded.status_code == 201
        data = uploaded.json()
        assert data["original_name"] == "widok.png"
        assert data["detected_content_type"] == "image/png"
        assert "storage_key" not in data

        asset = FileAsset.objects.get(pk=data["id"])
        stored_path = storage_root / str(organization.id) / asset.storage_key
        assert stored_path.read_bytes().startswith(b"\x89PNG")

        listing = client.get(f"/api/v1/folders/{folder.id}/files/")
        assert [item["id"] for item in listing.json()["files"]] == [str(asset.id)]
        preview = client.get(f"/api/v1/files/{asset.id}/preview/")
        assert preview.status_code == 200
        assert preview["Content-Type"].startswith("image/png")
        assert preview["X-Content-Type-Options"] == "nosniff"
        download = client.get(f"/api/v1/files/{asset.id}/download/")
        assert b"".join(download.streaming_content) == b"\x89PNG\r\n\x1a\nlocal-image-content"

        unknown = client.post(
            f"/api/v1/folders/{folder.id}/files/",
            {"file": png_upload(name="program.exe", content=b"MZ\x00unsafe")},
            format="multipart",
        )
        unknown_asset_id = unknown.json()["id"]
        unknown_preview = client.get(f"/api/v1/files/{unknown_asset_id}/preview/")
        assert unknown_preview["Content-Type"].startswith("application/octet-stream")
        assert unknown_preview["Content-Disposition"].startswith("attachment;")

        deleted = client.delete(f"/api/v1/files/{asset.id}/")
        assert deleted.status_code == 204
        asset.refresh_from_db()
        assert asset.state == FileAsset.State.DELETED
        assert asset.deleted_at is not None
        assert stored_path.exists()
        assert client.get(f"/api/v1/files/{asset.id}/download/").status_code == 404


@pytest.mark.django_db
def test_files_notes_and_links_are_tenant_scoped_and_user_content_is_not_fetched(workspace):
    _user, organization, project, folder, _second, client, storage_root = workspace
    with override_settings(FILE_STORAGE_ROOT=storage_root):
        upload_response = client.post(
            f"/api/v1/folders/{folder.id}/files/", {"file": png_upload()}, format="multipart"
        )
        asset_id = upload_response.json()["id"]
        note_response = client.post(
            f"/api/v1/folders/{folder.id}/notes/",
            {"title": "Uwaga", "content": "<script>alert(1)</script>"},
            format="json",
        )
        assert note_response.status_code == 201
        note = Note.objects.get(pk=note_response.json()["id"])
        assert note.content == "<script>alert(1)</script>"
        link_response = client.post(
            f"/api/v1/folders/{folder.id}/links/",
            {"title": "Dokumentacja", "url": "https://example.com/manual", "description": "Opis"},
            format="json",
        )
        assert link_response.status_code == 201
        link = Link.objects.get(pk=link_response.json()["id"])
        assert link.url == "https://example.com/manual"
        invalid = client.post(
            f"/api/v1/folders/{folder.id}/links/",
            {"title": "Lokalny", "url": "javascript:alert(1)"},
            format="json",
        )
        assert invalid.status_code == 400

        other_user = User.objects.create_user(
            email="other@example.com", password="a-strong-password", is_active=True
        )
        other_org = Organization.objects.create(name="Inny zakład", slug="inny-zaklad")
        OrganizationMembership.objects.create(
            organization=other_org, user=other_user, role=OrganizationMembership.Role.OWNER
        )
        other_client = APIClient()
        other_client.force_authenticate(other_user)
        other_session = other_client.session
        other_session["active_organization_id"] = str(other_org.id)
        other_session.save()
        assert other_client.get(f"/api/v1/files/{asset_id}/download/").status_code == 404
        assert other_client.patch(f"/api/v1/notes/{note.id}/", {}).status_code == 404
        assert other_client.patch(f"/api/v1/links/{link.id}/", {}).status_code == 404
        assert project.organization_id == organization.id


@pytest.mark.django_db
def test_move_and_task_attachment_require_same_company_folder_and_write_role(workspace):
    user, organization, project, folder, second_folder, client, storage_root = workspace
    with override_settings(FILE_STORAGE_ROOT=storage_root):
        upload_response = client.post(
            f"/api/v1/folders/{folder.id}/files/", {"file": png_upload()}, format="multipart"
        )
        asset_id = upload_response.json()["id"]
        task = Task.objects.create(
            organization=organization,
            project=project,
            folder=folder,
            title="Sprawdź plik",
            created_by=user,
        )
        foreign_folder_task = Task.objects.create(
            organization=organization,
            project=project,
            folder=second_folder,
            title="Inny folder",
            created_by=user,
        )
        invalid_attachment = client.post(
            f"/api/v1/files/{asset_id}/attachments/",
            {"task_id": str(foreign_folder_task.id)},
            format="json",
        )
        assert invalid_attachment.status_code == 400
        attach = client.post(
            f"/api/v1/files/{asset_id}/attachments/", {"task_id": str(task.id)}, format="json"
        )
        assert attach.status_code == 201
        assert FileAttachment.objects.filter(file_asset_id=asset_id, task=task).exists()
        bad_move = client.post(
            f"/api/v1/files/{asset_id}/move/", {"folder_id": str(second_folder.id)}, format="json"
        )
        assert bad_move.status_code == 400
        assert FileAsset.objects.get(pk=asset_id).folder_id == folder.id
        detach = client.delete(f"/api/v1/files/{asset_id}/attachments/{task.id}/")
        assert detach.status_code == 204
        moved = client.post(
            f"/api/v1/files/{asset_id}/move/", {"folder_id": str(second_folder.id)}, format="json"
        )
        assert moved.status_code == 200
        assert FileAsset.objects.get(pk=asset_id).folder_id == second_folder.id

        editor = User.objects.create_user(
            email="editor@example.com", password="a-strong-password", is_active=True
        )
        OrganizationMembership.objects.create(
            organization=organization, user=editor, role=OrganizationMembership.Role.EDITOR
        )
        ProjectMembership.objects.create(organization=organization, project=project, user=editor)
        editor_client = APIClient()
        editor_client.force_authenticate(editor)
        editor_session = editor_client.session
        editor_session["active_organization_id"] = str(organization.id)
        editor_session.save()
        assert editor_client.get(f"/api/v1/files/{asset_id}/download/").status_code == 200
        assert (
            editor_client.post(
                f"/api/v1/files/{asset_id}/move/", {"folder_id": str(folder.id)}, format="json"
            ).status_code
            == 200
        )


@pytest.mark.django_db
def test_unassigned_project_manager_can_read_but_cannot_write_files(workspace):
    _owner, organization, _project, folder, _second, client, storage_root = workspace
    with override_settings(FILE_STORAGE_ROOT=storage_root):
        uploaded = client.post(
            f"/api/v1/folders/{folder.id}/files/", {"file": png_upload()}, format="multipart"
        )
        asset_id = uploaded.json()["id"]
        manager = User.objects.create_user(
            email="manager@example.com", password="a-strong-password", is_active=True
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=manager,
            role=OrganizationMembership.Role.PROJECT_MANAGER,
        )
        manager_client = APIClient()
        manager_client.force_authenticate(manager)
        manager_session = manager_client.session
        manager_session["active_organization_id"] = str(organization.id)
        manager_session.save()
        assert manager_client.get(f"/api/v1/files/{asset_id}/download/").status_code == 200
        assert manager_client.patch(
            f"/api/v1/files/{asset_id}/", {"name": "unauthorized.png"}, format="json"
        ).status_code == 404
        assert manager_client.post(
            f"/api/v1/folders/{folder.id}/notes/",
            {"title": "No access", "content": ""},
            format="json",
        ).status_code == 404


@pytest.mark.django_db
def test_upload_limits_and_metadata_failure_leave_no_orphan_file(workspace, monkeypatch):
    _user, organization, _project, folder, _second, client, storage_root = workspace
    with override_settings(
        FILE_STORAGE_ROOT=storage_root,
        FILE_MAX_UPLOAD_BYTES=100,
        ORGANIZATION_FILE_QUOTA_BYTES=10,
    ):
        too_large = client.post(
            f"/api/v1/folders/{folder.id}/files/",
            {"file": png_upload(content=b"01234567890")},
            format="multipart",
        )
        assert too_large.status_code == 400
        assert not FileAsset.objects.exists()

    with override_settings(FILE_STORAGE_ROOT=storage_root):

        def fail_audit(**_kwargs):
            raise RuntimeError("local simulated metadata failure")

        monkeypatch.setattr("files_notes.application.workspace.record_event", fail_audit)
        client.raise_request_exception = False
        failure = client.post(
            f"/api/v1/folders/{folder.id}/files/",
            {"file": png_upload()},
            format="multipart",
        )
        assert failure.status_code == 500
        assert not FileAsset.objects.exists()
        assert not list((storage_root / str(organization.id)).glob("*"))
