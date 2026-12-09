from django.urls import path

from component_catalog.api_views import CatalogView, OrganizationComponentDetailView

urlpatterns = [
    path("", CatalogView.as_view(), name="component-catalog"),
    path(
        "<uuid:component_id>/",
        OrganizationComponentDetailView.as_view(),
        name="organization-component-detail",
    ),
    path(
        "<uuid:component_id>/archive/",
        OrganizationComponentDetailView.as_view(),
        name="organization-component-archive",
    ),
]
