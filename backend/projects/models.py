import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

from organizations.models import Organization


class ProjectStatus(models.TextChoices):
    DRAFT = "draft", "Szkic"
    ACTIVE = "active", "W realizacji"
    ON_HOLD = "on_hold", "Wstrzymany"
    COMPLETED = "completed", "Zakończony"
    CANCELLED = "cancelled", "Anulowany"


class ProjectRole(models.TextChoices):
    MANAGER = "manager", "Kierownik projektu"
    ENGINEER = "engineer", "Inżynier"
    VIEWER = "viewer", "Podgląd"


class MachineNodeKind(models.TextChoices):
    MACHINE = "machine", "Maszyna"
    ASSEMBLY = "assembly", "Zespół"
    SUBASSEMBLY = "subassembly", "Podzespół"
    COMPONENT = "component", "Komponent"


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="projects"
    )
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    customer_name = models.CharField(max_length=200, blank=True)
    status = models.CharField(
        max_length=16, choices=ProjectStatus.choices, default=ProjectStatus.DRAFT
    )
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    budget = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    budget_currency = models.CharField(
        max_length=3,
        default="PLN",
        validators=[
            RegexValidator(
                r"^[A-Z]{3}$", "Waluta musi być kodem ISO z trzech wielkich liter."
            )
        ],
    )
    archived_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_projects",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="uniq_project_org_code")
        ]
        indexes = [models.Index(fields=["organization", "status", "archived_at"])]
        ordering = ["-updated_at", "name", "id"]

    def clean(self):
        self.code = self.code.strip().upper()
        self.budget_currency = self.budget_currency.strip().upper()
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValidationError({"due_date": "Termin nie może poprzedzać daty rozpoczęcia."})

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class ProjectMembership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="project_memberships"
    )
    role = models.CharField(max_length=16, choices=ProjectRole.choices)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "user"], name="uniq_project_user")
        ]
        indexes = [models.Index(fields=["project", "is_active", "role"])]
        ordering = ["user__email"]

    def clean(self):
        if self.project_id and self.user_id:
            from identity.models import OrganizationMembership

            active_organization_membership = OrganizationMembership.objects.filter(
                organization_id=self.project.organization_id,
                user_id=self.user_id,
                is_active=True,
                organization__is_active=True,
            ).exists()
            if not active_organization_membership:
                raise ValidationError(
                    {"user": "Użytkownik nie należy do aktywnej organizacji projektu."}
                )


class MachineNode(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="machine_nodes"
    )
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="machine_nodes")
    parent = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="children"
    )
    kind = models.CharField(max_length=16, choices=MachineNodeKind.choices)
    name = models.CharField(max_length=200)
    technical_tag = models.CharField(max_length=100, blank=True)
    quantity = models.DecimalField(
        max_digits=16,
        decimal_places=4,
        default=1,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    unit = models.CharField(max_length=32, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_machine_nodes",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["organization", "project", "parent", "sort_order"]),
            models.Index(fields=["project", "technical_tag"]),
        ]
        ordering = ["sort_order", "name", "id"]

    def clean(self):
        if self.project_id and self.organization_id != self.project.organization_id:
            raise ValidationError({"organization": "Projekt należy do innej organizacji."})
        if self.parent_id and self.project_id:
            parent = self.parent
            if (
                parent.project_id != self.project_id
                or parent.organization_id != self.organization_id
            ):
                raise ValidationError(
                    {"parent": "Element nadrzędny musi należeć do tego projektu."}
                )
            allowed_parents = {
                MachineNodeKind.ASSEMBLY: {MachineNodeKind.MACHINE},
                MachineNodeKind.SUBASSEMBLY: {
                    MachineNodeKind.ASSEMBLY,
                    MachineNodeKind.SUBASSEMBLY,
                },
                MachineNodeKind.COMPONENT: {MachineNodeKind.SUBASSEMBLY},
            }
            if self.kind == MachineNodeKind.MACHINE or parent.kind not in allowed_parents.get(
                self.kind, set()
            ):
                raise ValidationError({"parent": "Nieprawidłowy poziom elementu w strukturze."})
        elif self.kind != MachineNodeKind.MACHINE:
            raise ValidationError({"parent": "Element główny struktury musi być maszyną."})

    def __str__(self) -> str:
        return f"{self.name} ({self.project.code})"


class NodeTemplate(models.Model):
    """Organization-owned, versioned structural snapshot reusable across projects."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="node_templates"
    )
    name = models.CharField(max_length=160)
    structure = models.JSONField()
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_node_templates",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"], name="uniq_node_template_org_name"
            )
        ]
        ordering = ["name", "id"]

    def __str__(self) -> str:
        return self.name
