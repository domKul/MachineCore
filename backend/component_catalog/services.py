from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from audit.services import record_audit
from component_catalog.models import OrganizationComponent


@transaction.atomic
def create_organization_component(*, organization, actor, values):
    reference = values.get("reference_component")
    if reference:
        for field in (
            "manufacturer_name",
            "manufacturer_part_number",
            "category_name",
            "unit_symbol",
        ):
            if not values.get(field):
                reference_field = {
                    "manufacturer_name": "manufacturer__name",
                    "manufacturer_part_number": "manufacturer_part_number",
                    "category_name": "category__name",
                    "unit_symbol": "unit__symbol",
                }[field]
                value = reference
                for part in reference_field.split("__"):
                    value = getattr(value, part)
                values[field] = value
        if not values.get("technical_parameters"):
            values["technical_parameters"] = reference.technical_parameters
        if not values.get("product_url"):
            values["product_url"] = reference.product_url
    values["normalized_manufacturer"] = values.get("manufacturer_name", "").casefold().strip()
    values["normalized_mpn"] = values.get("manufacturer_part_number", "").casefold().strip()
    item = OrganizationComponent.objects.create(organization=organization, **values)
    record_audit(
        action="catalog.organization_component.created",
        actor=actor,
        organization=organization,
        target=item,
    )
    return item


@transaction.atomic
def update_organization_component(*, item_id, organization, actor, values):
    item = OrganizationComponent.objects.select_for_update().get(
        pk=item_id, organization=organization
    )
    if item.archived_at:
        raise ValidationError("Zarchiwizowany komponent nie może być edytowany.")
    for field, value in values.items():
        setattr(item, field, value)
    item.normalized_manufacturer = item.manufacturer_name.casefold().strip()
    item.normalized_mpn = item.manufacturer_part_number.casefold().strip()
    item.save()
    record_audit(
        action="catalog.organization_component.updated",
        actor=actor,
        organization=organization,
        target=item,
    )
    return item


@transaction.atomic
def archive_organization_component(*, item_id, organization, actor):
    item = OrganizationComponent.objects.select_for_update().get(
        pk=item_id, organization=organization
    )
    if item.archived_at is None:
        item.archived_at = timezone.now()
        item.save(update_fields=["archived_at", "updated_at"])
        record_audit(
            action="catalog.organization_component.archived",
            actor=actor,
            organization=organization,
            target=item,
        )
    return item
