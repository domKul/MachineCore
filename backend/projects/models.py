import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower, Trim
from django.utils import timezone


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="projects"
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="projects_created",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [models.Index(fields=["organization", "is_archived", "name"])]

    def __str__(self) -> str:
        return self.name


class ProjectMembership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="project_memberships"
    )
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="project_memberships"
    )
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(default=timezone.now, editable=False)
    deactivated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "user"], name="uniq_project_member_user")
        ]
        indexes = [models.Index(fields=["organization", "user", "is_active"])]

    def __str__(self) -> str:
        return f"{self.user.email} — {self.project.name}"


class Folder(models.Model):
    class Color(models.TextChoices):
        BLUE = "#5B8DEF", "Niebieski"
        GREEN = "#42B883", "Zielony"
        PURPLE = "#A779E9", "Fioletowy"
        AMBER = "#E5A93D", "Bursztynowy"
        CORAL = "#EF6B73", "Koralowy"
        TEAL = "#3CBCC3", "Turkusowy"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="folders"
    )
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="folders")
    parent_folder = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="child_folders"
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    color = models.CharField(max_length=7, choices=Color.choices, default=Color.BLUE)
    sort_order = models.PositiveIntegerField(default=0)
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="folders_created",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "created_at", "id"]
        indexes = [models.Index(fields=["organization", "project", "is_archived", "sort_order"])]
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("name")), "project", name="uniq_project_folder_name_ci"
            )
        ]

    def __str__(self) -> str:
        return f"{self.project.name} / {self.name}"


class Task(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="tasks"
    )
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="tasks")
    folder = models.ForeignKey(Folder, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=240)
    description = models.TextField(blank=True)
    is_completed = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="tasks_created"
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["organization", "folder", "is_archived"]),
            models.Index(fields=["project", "is_archived", "is_completed"]),
        ]

    def __str__(self) -> str:
        return self.title


class MapNodePosition(models.Model):
    class NodeKind(models.TextChoices):
        PROJECT = "project", "Projekt"
        FOLDER = "folder", "Folder"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="map_node_positions"
    )
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="map_positions")
    node_kind = models.CharField(max_length=12, choices=NodeKind.choices)
    node_id = models.UUIDField()
    x = models.FloatField(validators=[MinValueValidator(-100000), MaxValueValidator(100000)])
    y = models.FloatField(validators=[MinValueValidator(-100000), MaxValueValidator(100000)])
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="map_positions_updated",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["project", "node_kind", "node_id"], name="uniq_project_map_node"
            )
        ]
        indexes = [models.Index(fields=["organization", "project"])]


class ProjectPurgeRecord(models.Model):
    organization_id = models.UUIDField()
    project_id = models.UUIDField(unique=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="project_purges",
    )
    storage_keys = models.JSONField(default=list)
    storage_cleared = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
