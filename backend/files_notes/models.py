import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class FileAsset(models.Model):
    class State(models.TextChoices):
        AVAILABLE = "available", "Dostępny"
        DELETED = "deleted", "Usunięty"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="file_assets"
    )
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="file_assets"
    )
    folder = models.ForeignKey(
        "projects.Folder", on_delete=models.PROTECT, related_name="file_assets"
    )
    storage_key = models.CharField(max_length=80, unique=True, editable=False)
    original_name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    declared_content_type = models.CharField(max_length=255, blank=True)
    detected_content_type = models.CharField(max_length=255, blank=True)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    state = models.CharField(max_length=16, choices=State.choices, default=State.AVAILABLE)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_files",
    )
    uploaded_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-uploaded_at", "id"]
        indexes = [
            models.Index(fields=["organization", "folder", "state", "uploaded_at"]),
            models.Index(fields=["organization", "state"]),
        ]


class FileAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="file_attachments"
    )
    file_asset = models.ForeignKey(FileAsset, on_delete=models.CASCADE, related_name="attachments")
    task = models.ForeignKey(
        "projects.Task", on_delete=models.CASCADE, related_name="file_attachments"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="file_attachments_created",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["file_asset", "task"], name="uniq_file_task_attachment")
        ]
        indexes = [models.Index(fields=["organization", "task"])]


class Note(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="folder_notes"
    )
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="notes")
    folder = models.ForeignKey("projects.Folder", on_delete=models.CASCADE, related_name="notes")
    title = models.CharField(max_length=200)
    content = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="notes_created"
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "id"]
        indexes = [models.Index(fields=["organization", "folder", "updated_at"])]


class Link(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="folder_links"
    )
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="links")
    folder = models.ForeignKey("projects.Folder", on_delete=models.CASCADE, related_name="links")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    url = models.URLField(max_length=2048)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="links_created"
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "id"]
        indexes = [models.Index(fields=["organization", "folder", "updated_at"])]
