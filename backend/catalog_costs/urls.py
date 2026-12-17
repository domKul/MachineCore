from django.urls import path

from catalog_costs import api

urlpatterns = [
    path("components/", api.component_list_create_view, name="component-list-create"),
    path(
        "components/warehouse/reports/<str:report>/",
        api.warehouse_report_view,
        name="warehouse-report",
    ),
    path(
        "components/warehouse/<str:reference>/",
        api.warehouse_component_view,
        name="warehouse-component",
    ),
    path(
        "components/warehouse/<str:reference>/stock/",
        api.warehouse_adjust_stock_view,
        name="warehouse-stock-adjustment",
    ),
    path("components/<uuid:component_id>/", api.component_detail_view, name="component-detail"),
    path(
        "components/<uuid:component_id>/archive/",
        api.component_archive_view,
        name="component-archive",
    ),
    path(
        "components/<uuid:component_id>/price-history/",
        api.component_history_view,
        name="component-price-history",
    ),
    path(
        "folders/<uuid:folder_id>/components/",
        api.folder_component_list_create_view,
        name="folder-component-list-create",
    ),
    path(
        "folder-components/<uuid:row_id>/",
        api.folder_component_detail_view,
        name="folder-component-detail",
    ),
    path(
        "folder-components/<uuid:row_id>/price-history/",
        api.folder_component_history_view,
        name="folder-component-price-history",
    ),
]
