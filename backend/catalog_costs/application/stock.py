import re
import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404

from catalog_costs.models import Component, StockMovement
from organizations.application.access import OrganizationContext, require_company_admin
from organizations.application.audit import record_event
from organizations.application.resource_access import lock_active_organization_for_resource_write

MAX_STOCK = 2_147_483_647


def warehouse_component(*, context: OrganizationContext, reference: str, lock=False) -> Component:
    components = Component.objects.filter(organization=context.organization, is_archived=False)
    if lock:
        components = components.select_for_update()
    try:
        if re.fullmatch(r"[1-9][0-9]{9}", reference):
            return components.get(warehouse_number=reference)
        return components.get(id=uuid.UUID(reference))
    except (ValueError, Component.DoesNotExist) as error:
        raise Http404 from error


@transaction.atomic
def adjust_stock(*, context: OrganizationContext, reference: str, delta: int, request_id):
    require_company_admin(context)
    return _adjust_stock(context=context, reference=reference, delta=delta, request_id=request_id)


@transaction.atomic
def adjust_project_stock(*, context: OrganizationContext, component_id, delta: int):
    """Apply a change authorized by the caller's project-folder write scope."""
    return _adjust_stock(
        context=context,
        reference=str(component_id),
        delta=delta,
        request_id=uuid.uuid4(),
        allow_archived=delta > 0,
    )


def _adjust_stock(*, context, reference, delta, request_id, allow_archived=False):
    if not delta or abs(delta) > MAX_STOCK:
        raise ValidationError({"delta": "Podaj dodatnią lub ujemną liczbę sztuk."})
    lock_active_organization_for_resource_write(organization_id=context.organization.id)
    if allow_archived:
        component = Component.objects.select_for_update().get(
            id=reference, organization=context.organization
        )
    else:
        component = warehouse_component(context=context, reference=reference, lock=True)
    existing = StockMovement.objects.filter(
        organization=context.organization, component=component, request_id=request_id
    ).first()
    if existing:
        if existing.delta != delta or existing.actor_id != context.membership.user.pk:
            raise ValidationError({"request_id": "Identyfikator operacji jest już używany."})
        return component
    previous = component.stock_quantity
    quantity = previous + delta
    if quantity < 0:
        raise ValidationError({"delta": "Nie można odjąć więcej sztuk niż jest na stanie."})
    if quantity > MAX_STOCK:
        raise ValidationError({"delta": "Przekroczono maksymalny stan magazynowy."})
    component.stock_quantity = quantity
    component.save(update_fields=["stock_quantity", "updated_at"])
    StockMovement.objects.create(
        organization=context.organization,
        component=component,
        request_id=request_id,
        delta=delta,
        previous_quantity=previous,
        new_quantity=quantity,
        actor=context.membership.user,
    )
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="stock.adjusted",
        target_type="component",
        target_id=component.id,
        metadata={"delta": delta, "previous": previous, "quantity": quantity},
    )
    return component
