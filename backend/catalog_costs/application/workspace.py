import re
import uuid
from decimal import Decimal, localcontext
from urllib.parse import urlsplit

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Q

from catalog_costs.application.stock import MAX_STOCK, adjust_project_stock, adjust_stock
from catalog_costs.models import (
    Component,
    FolderComponent,
    PriceHistory,
    StockMovement,
    generate_warehouse_number,
)
from organizations.application.access import OrganizationContext, require_company_admin
from organizations.application.audit import record_event
from organizations.application.resource_access import lock_active_organization_for_resource_write
from projects.application.authorization import COMPANY_ROLES
from projects.application.file_access import folder_resource_scope

_UNSET = object()


def _stock_units(quantity, unit):
    if quantity != quantity.to_integral_value() or not 1 <= quantity <= MAX_STOCK:
        raise ValidationError({"quantity": "Ze stanu wybierz całkowitą liczbę sztuk."})
    if unit.strip().lower() not in {"szt", "szt."}:
        raise ValidationError({"unit": "Pozycja ze stanu musi mieć jednostkę szt."})
    return int(quantity)


def _clean_text(value: str, *, field: str, required: bool = False) -> str:
    normalized = value.strip()
    if required and not normalized:
        raise ValidationError({field: "To pole jest wymagane."})
    return normalized


def _currency(value: str) -> str:
    normalized = value.strip().upper()
    if re.fullmatch(r"[A-Z]{3}", normalized) is None:
        raise ValidationError({"currency": "Użyj trzyliterowego kodu waluty."})
    return normalized


def _tax_basis(value: str) -> str:
    if value not in Component.TaxBasis.values:
        raise ValidationError({"tax_basis": "Wybierz netto, brutto lub nieznaną podstawę ceny."})
    return value


def _web_url(value: str, *, field: str) -> str:
    normalized = value.strip()
    if not normalized:
        return ""
    parsed = urlsplit(normalized)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValidationError({field: "Adres musi używać HTTP lub HTTPS."})
    return normalized


def can_manage_catalog(context: OrganizationContext) -> bool:
    return context.membership.role in COMPANY_ROLES


def _require_catalog_manager(context: OrganizationContext) -> None:
    require_company_admin(context)


def _folder_scope(*, context: OrganizationContext, folder_id, write: bool = False):
    scope = folder_resource_scope(context=context, folder_id=folder_id, write=write)
    if scope is None:
        if write:
            raise PermissionDenied("Nie masz uprawnień do edycji tego folderu.")
        raise PermissionDenied("Folder nie istnieje w aktywnej firmie.")
    return scope


def component_queryset(*, context: OrganizationContext, include_archived=False):
    components = Component.objects.filter(organization=context.organization)
    if not include_archived:
        components = components.filter(is_archived=False)
    return components


@transaction.atomic
def create_component(
    *,
    context: OrganizationContext,
    name: str,
    currency: str | None = None,
    manufacturer="",
    part_number="",
    description="",
    default_unit_price=None,
    tax_basis=Component.TaxBasis.UNKNOWN,
    supplier="",
    product_url="",
    photo_url="",
    documentation_url="",
    initial_stock_quantity=0,
) -> Component:
    _require_catalog_manager(context)
    if not isinstance(initial_stock_quantity, int) or not 0 <= initial_stock_quantity <= MAX_STOCK:
        raise ValidationError({"initial_stock_quantity": "Podaj poprawną liczbę sztuk."})
    if default_unit_price is not None and default_unit_price < 0:
        raise ValidationError({"default_unit_price": "Cena nie może być ujemna."})
    component = Component(
        organization=context.organization,
        name=_clean_text(name, field="name", required=True),
        manufacturer=_clean_text(manufacturer, field="manufacturer"),
        part_number=_clean_text(part_number, field="part_number"),
        description=description.strip(),
        default_unit_price=default_unit_price,
        currency=_currency(currency or context.organization.default_currency),
        tax_basis=_tax_basis(tax_basis),
        supplier=_clean_text(supplier, field="supplier"),
        product_url=_web_url(product_url, field="product_url"),
        photo_url=_web_url(photo_url, field="photo_url"),
        documentation_url=_web_url(documentation_url, field="documentation_url"),
        created_by=context.membership.user,
    )
    for _ in range(10):
        try:
            with transaction.atomic():
                component.save(force_insert=True)
            break
        except IntegrityError:
            if not Component.objects.filter(warehouse_number=component.warehouse_number).exists():
                raise
            component.warehouse_number = generate_warehouse_number()
    else:
        raise ValidationError("Nie udało się nadać numeru magazynowego. Spróbuj ponownie.")
    if initial_stock_quantity:
        component = adjust_stock(
            context=context,
            reference=str(component.id),
            delta=initial_stock_quantity,
            request_id=uuid.uuid4(),
        )
    if component.default_unit_price is not None:
        _record_price_change(
            context=context,
            component=component,
            old_amount=None,
            new_amount=component.default_unit_price,
            old_currency="",
            new_currency=component.currency,
            old_tax_basis="",
            new_tax_basis=component.tax_basis,
            source_url=component.product_url,
        )
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="component.created",
        target_type="component",
        target_id=component.id,
    )
    return component


def _record_price_change(
    *,
    context,
    component=None,
    folder_component=None,
    old_amount,
    new_amount,
    old_currency,
    new_currency,
    old_tax_basis,
    new_tax_basis,
    source_url="",
):
    return PriceHistory.objects.create(
        organization=context.organization,
        component=component,
        folder_component=folder_component,
        old_amount=old_amount,
        new_amount=new_amount,
        old_currency=old_currency,
        new_currency=new_currency,
        old_tax_basis=old_tax_basis,
        new_tax_basis=new_tax_basis,
        source=PriceHistory.Source.MANUAL,
        source_url=source_url,
        actor=context.membership.user,
    )


@transaction.atomic
def update_component(*, context: OrganizationContext, component: Component, **changes) -> Component:
    _require_catalog_manager(context)
    if component.organization_id != context.organization.id:
        raise PermissionDenied("Komponent nie należy do tej firmy.")
    component = Component.objects.select_for_update().get(
        id=component.id, organization=context.organization
    )
    old_price = component.default_unit_price
    old_currency = component.currency
    old_tax_basis = component.tax_basis
    changes = dict(changes)
    price_change_requested = any(
        key in changes for key in ("default_unit_price", "currency", "tax_basis")
    )
    for field in ("name", "manufacturer", "part_number", "description", "supplier"):
        if field in changes:
            value = changes[field]
            setattr(
                component,
                field,
                value.strip()
                if field == "description"
                else _clean_text(value, field=field, required=field == "name"),
            )
    for field in ("product_url", "photo_url", "documentation_url"):
        if field in changes:
            setattr(component, field, _web_url(changes[field], field=field))
    if "default_unit_price" in changes:
        component.default_unit_price = changes["default_unit_price"]
    if "currency" in changes:
        component.currency = _currency(changes["currency"])
    if "tax_basis" in changes:
        component.tax_basis = _tax_basis(changes["tax_basis"])
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    if component.default_unit_price is not None and component.default_unit_price < 0:
        raise ValidationError({"default_unit_price": "Cena nie może być ujemna."})
    component.save(update_fields=[*changes.keys(), "updated_at"])
    if price_change_requested and (
        old_price != component.default_unit_price
        or old_currency != component.currency
        or old_tax_basis != component.tax_basis
    ):
        _record_price_change(
            context=context,
            component=component,
            old_amount=old_price,
            new_amount=component.default_unit_price,
            old_currency=old_currency,
            new_currency=component.currency,
            old_tax_basis=old_tax_basis,
            new_tax_basis=component.tax_basis,
            source_url=component.product_url,
        )
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="component.updated",
        target_type="component",
        target_id=component.id,
        metadata={"fields": sorted(changes)},
    )
    return component


@transaction.atomic
def set_component_archived(*, context: OrganizationContext, component: Component, archived: bool):
    _require_catalog_manager(context)
    if component.organization_id != context.organization.id:
        raise PermissionDenied("Komponent nie należy do tej firmy.")
    if component.is_archived == archived:
        return component
    component.is_archived = archived
    component.save(update_fields=["is_archived", "updated_at"])
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="component.archived" if archived else "component.restored",
        target_type="component",
        target_id=component.id,
    )
    return component


@transaction.atomic
def delete_component(*, context: OrganizationContext, component_id):
    _require_catalog_manager(context)
    lock_active_organization_for_resource_write(organization_id=context.organization.id)
    component = Component.objects.select_for_update().get(
        id=component_id, organization=context.organization
    )
    rows = FolderComponent.objects.filter(component=component)
    if rows.exclude(
        organization=context.organization,
        project__organization=context.organization,
        folder__organization=context.organization,
        folder__project_id=F("project_id"),
    ).exists():
        raise PermissionDenied("Wykryto dane spoza aktywnej firmy.")
    if rows.filter(is_archived=False).exists():
        raise ValidationError(
            "Komponent jest używany w folderze projektu. Usuń go najpierw z folderów "
            "lub zarchiwizuj komponent w katalogu."
        )
    prices = PriceHistory.objects.filter(Q(component=component) | Q(folder_component__in=rows))
    movements = StockMovement.objects.filter(component=component)
    if prices.exclude(organization=context.organization).exists() or movements.exclude(
        organization=context.organization
    ).exists():
        raise PermissionDenied("Wykryto dane spoza aktywnej firmy.")
    component_id = component.id
    metadata = {
        "name": component.name,
        "price_history_count": prices.count(),
        "stock_movement_count": movements.count(),
        "archived_folder_row_count": rows.count(),
        "stock_quantity": component.stock_quantity,
    }
    prices.delete()
    rows.delete()
    component.delete()
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="component.deleted",
        target_type="component",
        target_id=component_id,
        metadata=metadata,
    )


def _folder_component_queryset(*, context: OrganizationContext, folder_id, include_archived=False):
    scope = _folder_scope(context=context, folder_id=folder_id)
    rows = FolderComponent.objects.filter(
        organization_id=scope.organization_id,
        project_id=scope.project_id,
        folder_id=scope.folder_id,
        component__organization_id=scope.organization_id,
    ).select_related("component")
    if not include_archived:
        rows = rows.filter(is_archived=False)
    return scope, rows


def folder_component_summary(*, context: OrganizationContext, folder_id, include_archived=False):
    _scope, rows = _folder_component_queryset(
        context=context, folder_id=folder_id, include_archived=include_archived
    )
    items = list(rows)
    groups: dict[tuple[str, str, str], dict] = {}
    with localcontext() as decimal_context:
        decimal_context.prec = 50
        for item in items:
            if item.is_archived:
                continue
            key = (item.currency, item.tax_basis, item.unit)
            group = groups.setdefault(
                key,
                {
                    "currency": item.currency,
                    "tax_basis": item.tax_basis,
                    "unit": item.unit,
                    "amount": Decimal(0),
                    "priced_count": 0,
                    "missing_price_count": 0,
                },
            )
            if item.unit_price is None:
                group["missing_price_count"] += 1
            else:
                group["amount"] += item.quantity * item.unit_price
                group["priced_count"] += 1
    totals = []
    for group in sorted(
        groups.values(), key=lambda value: (value["currency"], value["tax_basis"], value["unit"])
    ):
        amount = group["amount"] if group["priced_count"] else None
        totals.append(
            {
                "currency": group["currency"],
                "tax_basis": group["tax_basis"],
                "unit": group["unit"],
                "amount": str(amount) if amount is not None else None,
                "priced_count": group["priced_count"],
                "missing_price_count": group["missing_price_count"],
            }
        )
    return items, totals


@transaction.atomic
def add_folder_component(
    *,
    context: OrganizationContext,
    folder_id,
    component_id,
    quantity: Decimal,
    unit: str,
    from_stock=False,
    unit_price=_UNSET,
    currency=None,
    tax_basis=None,
    item_url=None,
) -> FolderComponent:
    scope = _folder_scope(context=context, folder_id=folder_id, write=True)
    lock_active_organization_for_resource_write(organization_id=scope.organization_id)
    component = Component.objects.select_for_update().filter(
        id=component_id, organization_id=scope.organization_id, is_archived=False
    ).first()
    if component is None:
        raise ValidationError({"component_id": "Wybierz aktywny komponent z katalogu tej firmy."})
    price = component.default_unit_price if unit_price is _UNSET else unit_price
    selected_currency = _currency(currency or component.currency)
    selected_tax_basis = _tax_basis(tax_basis or component.tax_basis)
    if price is not None and price < 0:
        raise ValidationError({"unit_price": "Cena nie może być ujemna."})
    if quantity <= 0:
        raise ValidationError({"quantity": "Ilość musi być większa od zera."})
    if from_stock:
        stock_units = _stock_units(quantity, unit)
    if FolderComponent.objects.filter(
        organization_id=scope.organization_id,
        project_id=scope.project_id,
        folder_id=scope.folder_id,
        component=component,
        is_archived=False,
    ).exists():
        raise ValidationError({"component_id": "Ten komponent jest już dodany do folderu."})
    row = FolderComponent.objects.create(
        organization_id=scope.organization_id,
        project_id=scope.project_id,
        folder_id=scope.folder_id,
        component=component,
        from_stock=from_stock,
        quantity=quantity,
        unit=_clean_text(unit, field="unit", required=True),
        unit_price=price,
        currency=selected_currency,
        tax_basis=selected_tax_basis,
        item_url=_web_url(
            item_url if item_url is not None else component.product_url, field="item_url"
        ),
        created_by=context.membership.user,
    )
    if from_stock:
        adjust_project_stock(context=context, component_id=component.id, delta=-stock_units)
    if price is not None:
        _record_price_change(
            context=context,
            folder_component=row,
            old_amount=None,
            new_amount=price,
            old_currency="",
            new_currency=selected_currency,
            old_tax_basis="",
            new_tax_basis=selected_tax_basis,
            source_url=row.item_url,
        )
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="folder_component.added",
        target_type="folder_component",
        target_id=row.id,
        metadata={"folder_id": str(scope.folder_id), "component_id": str(component.id)},
    )
    return row


@transaction.atomic
def update_folder_component(*, context: OrganizationContext, row: FolderComponent, **changes):
    scope = _folder_scope(context=context, folder_id=row.folder_id, write=True)
    if row.organization_id != scope.organization_id or row.project_id != scope.project_id:
        raise PermissionDenied("Pozycja nie należy do tego folderu.")
    row = (
        FolderComponent.objects.select_for_update(of=("self",))
        .select_related("component")
        .get(
            id=row.id,
            organization_id=scope.organization_id,
            project_id=scope.project_id,
            folder_id=scope.folder_id,
        )
    )
    old_price, old_currency, old_basis = row.unit_price, row.currency, row.tax_basis
    old_quantity = row.quantity
    if row.is_archived:
        raise ValidationError("Nie można zmieniać usuniętej pozycji.")
    changes = dict(changes)
    for field in ("quantity", "unit"):
        if field in changes:
            value = changes[field]
            setattr(
                row,
                field,
                _clean_text(value, field=field, required=True) if field == "unit" else value,
            )
    if "unit_price" in changes:
        row.unit_price = changes["unit_price"]
    if "currency" in changes:
        row.currency = _currency(changes["currency"])
    if "tax_basis" in changes:
        row.tax_basis = _tax_basis(changes["tax_basis"])
    if "item_url" in changes:
        row.item_url = _web_url(changes["item_url"], field="item_url")
    if not changes:
        raise ValidationError("Nie wskazano zmian do zapisania.")
    if row.unit_price is not None and row.unit_price < 0:
        raise ValidationError({"unit_price": "Cena nie może być ujemna."})
    if row.quantity <= 0:
        raise ValidationError({"quantity": "Ilość musi być większa od zera."})
    if row.from_stock:
        difference = _stock_units(old_quantity, row.unit) - _stock_units(row.quantity, row.unit)
        if difference:
            adjust_project_stock(context=context, component_id=row.component_id, delta=difference)
    row.save(update_fields=[*changes.keys(), "updated_at"])
    if old_price != row.unit_price or old_currency != row.currency or old_basis != row.tax_basis:
        _record_price_change(
            context=context,
            folder_component=row,
            old_amount=old_price,
            new_amount=row.unit_price,
            old_currency=old_currency,
            new_currency=row.currency,
            old_tax_basis=old_basis,
            new_tax_basis=row.tax_basis,
            source_url=row.item_url,
        )
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="folder_component.updated",
        target_type="folder_component",
        target_id=row.id,
        metadata={"fields": sorted(changes)},
    )
    return row


@transaction.atomic
@transaction.atomic
def set_folder_component_archived(*, context: OrganizationContext, row: FolderComponent):
    scope = _folder_scope(context=context, folder_id=row.folder_id, write=True)
    if (
        row.organization_id != scope.organization_id
        or row.project_id != scope.project_id
        or row.folder_id != scope.folder_id
    ):
        raise PermissionDenied("Pozycja nie należy do tej firmy.")
    row = FolderComponent.objects.select_for_update().get(
        id=row.id, organization_id=scope.organization_id, folder_id=scope.folder_id
    )
    if row.is_archived:
        return row
    if row.from_stock:
        adjust_project_stock(
            context=context,
            component_id=row.component_id,
            delta=_stock_units(row.quantity, row.unit),
        )
    row.is_archived = True
    row.save(update_fields=["is_archived", "updated_at"])
    record_event(
        organization=context.organization,
        actor=context.membership.user,
        action="folder_component.removed",
        target_type="folder_component",
        target_id=row.id,
    )
    return row


def component_history(*, context: OrganizationContext, component_id):
    if not Component.objects.filter(id=component_id, organization=context.organization).exists():
        raise PermissionDenied("Komponent nie istnieje w aktywnej firmie.")
    return PriceHistory.objects.filter(
        organization=context.organization, component_id=component_id
    ).select_related("actor")


def folder_component_history(*, context: OrganizationContext, row: FolderComponent):
    scope = _folder_scope(context=context, folder_id=row.folder_id)
    if (
        row.organization_id != scope.organization_id
        or row.project_id != scope.project_id
        or row.folder_id != scope.folder_id
    ):
        raise PermissionDenied("Pozycja nie istnieje w aktywnej firmie.")
    return PriceHistory.objects.filter(
        organization_id=scope.organization_id, folder_component=row
    ).select_related("actor")
