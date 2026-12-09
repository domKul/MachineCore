from django.contrib import admin
from django.db import transaction

from audit.services import record_audit
from component_catalog.models import (
    Component,
    ComponentCategory,
    Manufacturer,
    OrganizationComponent,
    Unit,
)


class CatalogAdmin(admin.ModelAdmin):
    @transaction.atomic
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        action = "updated" if change else "created"
        record_audit(
            action=f"catalog.{obj._meta.model_name}.{action}",
            actor=request.user,
            organization=getattr(obj, "organization", None),
            target=obj,
        )

    @transaction.atomic
    def delete_model(self, request, obj):
        record_audit(
            action=f"catalog.{obj._meta.model_name}.deleted",
            actor=request.user,
            organization=getattr(obj, "organization", None),
            target=obj,
        )
        super().delete_model(request, obj)

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        objects = list(queryset)
        for obj in objects:
            record_audit(
                action=f"catalog.{obj._meta.model_name}.deleted",
                actor=request.user,
                organization=getattr(obj, "organization", None),
                target=obj,
            )
        super().delete_queryset(request, queryset)


@admin.register(Component)
class ComponentAdmin(CatalogAdmin):
    list_display = ["name", "manufacturer", "manufacturer_part_number", "category", "unit"]
    search_fields = ["name", "manufacturer_part_number", "manufacturer__name"]
    list_filter = ["manufacturer", "category"]


@admin.register(OrganizationComponent)
class OrganizationComponentAdmin(CatalogAdmin):
    list_display = [
        "name",
        "organization",
        "manufacturer_name",
        "manufacturer_part_number",
        "archived_at",
    ]
    search_fields = ["name", "manufacturer_part_number", "organization__name"]
    list_filter = ["organization", "archived_at"]
    readonly_fields = ["normalized_manufacturer", "normalized_mpn"]

    def save_model(self, request, obj, form, change):
        obj.normalized_manufacturer = obj.manufacturer_name.casefold().strip()
        obj.normalized_mpn = obj.manufacturer_part_number.casefold().strip()
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


for model in (Manufacturer, ComponentCategory, Unit):
    admin.site.register(model, CatalogAdmin)
