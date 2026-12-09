from django.contrib import admin

from component_catalog.models import Component, ComponentCategory, Manufacturer, OrganizationComponent, Unit


@admin.register(Component)
class ComponentAdmin(admin.ModelAdmin):
    list_display = ["name", "manufacturer", "manufacturer_part_number", "category", "unit"]
    search_fields = ["name", "manufacturer_part_number", "manufacturer__name"]
    list_filter = ["manufacturer", "category"]


@admin.register(OrganizationComponent)
class OrganizationComponentAdmin(admin.ModelAdmin):
    list_display = ["name", "organization", "manufacturer_name", "manufacturer_part_number", "archived_at"]
    search_fields = ["name", "manufacturer_part_number", "organization__name"]
    list_filter = ["organization", "archived_at"]
    readonly_fields = ["normalized_manufacturer", "normalized_mpn"]


admin.site.register([Manufacturer, ComponentCategory, Unit])
