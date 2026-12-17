from django.db.models import F, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError as ApiValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from catalog_costs.application.reports import audit_pdf, inventory_pdf, qr_labels_pdf
from catalog_costs.application.stock import adjust_stock, warehouse_component
from catalog_costs.application.workspace import (
    add_folder_component,
    can_manage_catalog,
    component_history,
    component_queryset,
    create_component,
    delete_component,
    folder_component_history,
    folder_component_summary,
    set_component_archived,
    set_folder_component_archived,
    update_component,
    update_folder_component,
)
from catalog_costs.models import Component, FolderComponent
from catalog_costs.serializers import (
    ArchiveSerializer,
    ComponentCreateSerializer,
    ComponentSerializer,
    ComponentUpdateSerializer,
    FolderComponentCreateSerializer,
    FolderComponentSerializer,
    FolderComponentUpdateSerializer,
    PriceHistorySerializer,
    StockAdjustmentSerializer,
)
from organizations.application.access import require_active_context, require_company_admin
from projects.application.file_access import folder_resource_scope


def _include_archived(request) -> bool:
    value = request.query_params.get("include_archived", "false").lower()
    if value not in {"true", "false", "1", "0"}:
        raise ApiValidationError({"include_archived": "Użyj wartości true albo false."})
    return value in {"true", "1"}


def _component_for_context(context, component_id) -> Component:
    return get_object_or_404(
        Component.objects.filter(organization=context.organization), id=component_id
    )


def _folder_component_for_context(context, row_id) -> FolderComponent:
    return get_object_or_404(
        FolderComponent.objects.select_related("folder", "project", "component").filter(
            id=row_id,
            organization=context.organization,
            folder__organization=context.organization,
            project__organization=context.organization,
            component__organization=context.organization,
            folder__project_id=F("project_id"),
        )
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def component_list_create_view(request):
    context = require_active_context(request)
    if request.method == "GET":
        components = component_queryset(
            context=context, include_archived=_include_archived(request)
        )
        query = request.query_params.get("q", "").strip()
        if len(query) > 160:
            raise ApiValidationError({"q": "Wpisz maksymalnie 160 znaków."})
        if query:
            components = components.filter(
                Q(name__icontains=query)
                | Q(manufacturer__icontains=query)
                | Q(part_number__icontains=query)
                | Q(warehouse_number__icontains=query)
                | Q(supplier__icontains=query)
            )
        try:
            limit = int(request.query_params.get("limit", "50"))
            offset = int(request.query_params.get("offset", "0"))
        except ValueError as error:
            raise ApiValidationError(
                {"pagination": "Limit i offset muszą być liczbami całkowitymi."}
            ) from error
        if not 1 <= limit <= 100 or offset < 0:
            raise ApiValidationError(
                {"pagination": "Limit musi wynosić od 1 do 100, a offset nie może być ujemny."}
            )
        total_count = components.count()
        page = components[offset : offset + limit]
        next_offset = offset + limit if offset + limit < total_count else None
        return Response(
            {
                "components": ComponentSerializer(page, many=True).data,
                "can_manage_catalog": can_manage_catalog(context),
                "default_currency": context.organization.default_currency,
                "count": total_count,
                "next_offset": next_offset,
            }
        )
    serializer = ComponentCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    component = create_component(context=context, **serializer.validated_data)
    return Response(ComponentSerializer(component).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def component_detail_view(request, component_id):
    context = require_active_context(request)
    component = _component_for_context(context, component_id)
    if request.method == "GET":
        return Response(ComponentSerializer(component).data)
    if request.method == "DELETE":
        delete_component(context=context, component_id=component.id)
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = ComponentUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    component = update_component(context=context, component=component, **serializer.validated_data)
    return Response(ComponentSerializer(component).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def warehouse_component_view(request, reference):
    context = require_active_context(request)
    component = warehouse_component(context=context, reference=reference)
    return Response({
        **ComponentSerializer(component).data,
        "can_adjust_stock": can_manage_catalog(context),
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def warehouse_adjust_stock_view(request, reference):
    context = require_active_context(request)
    serializer = StockAdjustmentSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    component = adjust_stock(context=context, reference=reference, **serializer.validated_data)
    return Response({
        **ComponentSerializer(component).data,
        "can_adjust_stock": can_manage_catalog(context),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def warehouse_report_view(request, report):
    context = require_active_context(request)
    reports = {
        "labels": (qr_labels_pdf, "etykiety-qr.pdf"),
        "inventory": (inventory_pdf, "inwentaryzacja.pdf"),
        "audit": (audit_pdf, "audyt-magazynu.pdf"),
    }
    if report not in reports:
        raise Http404
    if report == "audit":
        require_company_admin(context)
    generate, filename = reports[report]
    response = FileResponse(generate(context), as_attachment=True, filename=filename)
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def component_archive_view(request, component_id):
    context = require_active_context(request)
    component = _component_for_context(context, component_id)
    serializer = ArchiveSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    component = set_component_archived(
        context=context, component=component, **serializer.validated_data
    )
    return Response(ComponentSerializer(component).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def component_history_view(request, component_id):
    context = require_active_context(request)
    component = _component_for_context(context, component_id)
    history = component_history(context=context, component_id=component.id)
    return Response({"history": PriceHistorySerializer(history, many=True).data})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def folder_component_list_create_view(request, folder_id):
    context = require_active_context(request)
    if request.method == "GET":
        include_archived = _include_archived(request)
        rows, totals = folder_component_summary(
            context=context, folder_id=folder_id, include_archived=include_archived
        )
        scope = folder_resource_scope(context=context, folder_id=folder_id)
        writable = (
            folder_resource_scope(context=context, folder_id=folder_id, write=True) is not None
        )
        return Response(
            {
                "components": FolderComponentSerializer(rows, many=True).data,
                "totals": totals,
                "permissions": {"edit_content": writable},
                "project_id": str(scope.project_id),
                "folder_id": str(scope.folder_id),
            }
        )
    serializer = FolderComponentCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    row = add_folder_component(context=context, folder_id=folder_id, **serializer.validated_data)
    return Response(FolderComponentSerializer(row).data, status=status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def folder_component_detail_view(request, row_id):
    context = require_active_context(request)
    row = _folder_component_for_context(context, row_id)
    if request.method == "DELETE":
        row = set_folder_component_archived(context=context, row=row)
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = FolderComponentUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    row = update_folder_component(context=context, row=row, **serializer.validated_data)
    return Response(FolderComponentSerializer(row).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def folder_component_history_view(request, row_id):
    context = require_active_context(request)
    row = _folder_component_for_context(context, row_id)
    history = folder_component_history(context=context, row=row)
    return Response({"history": PriceHistorySerializer(history, many=True).data})
