import uuid

from django.db import models
from django.db.models import Q

from organizations.models import Organization


class Manufacturer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160, unique=True)
    website_url = models.URLField(max_length=500, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ComponentCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "component categories"

    def __str__(self):
        return self.name


class Unit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    symbol = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["symbol"]

    def __str__(self):
        return self.symbol


class Component(models.Model):
    """Shared, platform-managed component facts. Project quantities never live here."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.PROTECT, related_name="components"
    )
    manufacturer_part_number = models.CharField(max_length=120)
    category = models.ForeignKey(
        ComponentCategory, on_delete=models.PROTECT, related_name="components"
    )
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, related_name="components")
    technical_parameters = models.JSONField(default=dict, blank=True)
    product_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["manufacturer__name", "manufacturer_part_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "manufacturer_part_number"],
                name="uniq_global_component_mpn",
            )
        ]

    def __str__(self):
        return f"{self.manufacturer} {self.manufacturer_part_number}"


class OrganizationComponent(models.Model):
    """Organization-owned catalog record, optionally curated from a shared component."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="catalog_components"
    )
    reference_component = models.ForeignKey(
        Component,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="organization_entries",
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    manufacturer_name = models.CharField(max_length=160, blank=True)
    manufacturer_part_number = models.CharField(max_length=120, blank=True)
    normalized_manufacturer = models.CharField(max_length=160, blank=True, editable=False)
    normalized_mpn = models.CharField(max_length=120, blank=True, editable=False)
    category_name = models.CharField(max_length=120, blank=True)
    unit_symbol = models.CharField(max_length=32, blank=True)
    technical_parameters = models.JSONField(default=dict, blank=True)
    product_url = models.URLField(max_length=500, blank=True)
    document_links = models.JSONField(default=list, blank=True)
    private_notes = models.TextField(blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [
            models.Index(
                fields=["organization", "archived_at", "name"], name="component_org_active_name_idx"
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "normalized_manufacturer", "normalized_mpn"],
                condition=~Q(normalized_manufacturer="") & ~Q(normalized_mpn=""),
                name="uniq_org_catalog_manufacturer_mpn",
            )
        ]

    def __str__(self):
        return self.name
