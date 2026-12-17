import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


def generate_warehouse_number():
    return str(1_000_000_000 + secrets.randbelow(9_000_000_000))


class Component(models.Model):
    class TaxBasis(models.TextChoices):
        UNKNOWN = "unknown", "Nieznana"
        NET = "net", "Netto"
        GROSS = "gross", "Brutto"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    warehouse_number = models.CharField(
        max_length=10, unique=True, default=generate_warehouse_number, editable=False
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="components"
    )
    name = models.CharField(max_length=240)
    manufacturer = models.CharField(max_length=200, blank=True)
    part_number = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True)
    default_unit_price = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    currency = models.CharField(max_length=3)
    tax_basis = models.CharField(max_length=8, choices=TaxBasis.choices, default=TaxBasis.UNKNOWN)
    supplier = models.CharField(max_length=240, blank=True)
    product_url = models.URLField(max_length=2048, blank=True)
    photo_url = models.URLField(max_length=2048, blank=True)
    documentation_url = models.URLField(max_length=2048, blank=True)
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="components_created",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [
            models.Index(fields=["organization", "is_archived", "name"]),
            models.Index(fields=["organization", "part_number"]),
        ]


class StockMovement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT)
    component = models.ForeignKey(
        Component, on_delete=models.CASCADE, related_name="stock_movements"
    )
    request_id = models.UUIDField()
    delta = models.IntegerField()
    previous_quantity = models.PositiveIntegerField()
    new_quantity = models.PositiveIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["component", "request_id"], name="unique_stock_request")
        ]
        ordering = ["-created_at"]


class FolderComponent(models.Model):
    class TaxBasis(models.TextChoices):
        UNKNOWN = "unknown", "Nieznana"
        NET = "net", "Netto"
        GROSS = "gross", "Brutto"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="folder_components"
    )
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="folder_components"
    )
    folder = models.ForeignKey(
        "projects.Folder", on_delete=models.CASCADE, related_name="folder_components"
    )
    component = models.ForeignKey(Component, on_delete=models.PROTECT, related_name="folder_rows")
    from_stock = models.BooleanField(default=False)
    quantity = models.DecimalField(
        max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))]
    )
    unit = models.CharField(max_length=32)
    unit_price = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    currency = models.CharField(max_length=3)
    tax_basis = models.CharField(max_length=8, choices=TaxBasis.choices, default=TaxBasis.UNKNOWN)
    item_url = models.URLField(max_length=2048, blank=True)
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="folder_components_created",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["folder", "component"],
                condition=Q(is_archived=False),
                name="uniq_active_component_per_folder",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "folder", "is_archived"]),
            models.Index(fields=["organization", "project", "folder"]),
        ]


class PriceHistory(models.Model):
    class Source(models.TextChoices):
        MANUAL = "manual", "Ręcznie"
        AI_APPROVED = "ai_approved", "Zatwierdzone przez AI"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="price_history"
    )
    component = models.ForeignKey(
        Component, on_delete=models.PROTECT, related_name="price_history", null=True, blank=True
    )
    folder_component = models.ForeignKey(
        FolderComponent,
        on_delete=models.PROTECT,
        related_name="price_history",
        null=True,
        blank=True,
    )
    old_amount = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    new_amount = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    old_currency = models.CharField(max_length=3, blank=True)
    new_currency = models.CharField(max_length=3)
    old_tax_basis = models.CharField(max_length=8, blank=True)
    new_tax_basis = models.CharField(max_length=8)
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.MANUAL)
    source_url = models.URLField(max_length=2048, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="price_history_created",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(component__isnull=False, folder_component__isnull=True)
                    | Q(component__isnull=True, folder_component__isnull=False)
                ),
                name="price_history_one_target",
            ),
            models.CheckConstraint(
                condition=Q(old_amount__isnull=False) | Q(new_amount__isnull=False),
                name="price_history_has_amount",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "component", "-created_at"]),
            models.Index(fields=["organization", "folder_component", "-created_at"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValueError("Historia cen jest niezmienna.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Historia cen jest niezmienna.")
