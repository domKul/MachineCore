from django.urls import path

from projects.api_views import (
    MachineNodeArchiveView,
    MachineNodeDetailView,
    MachineNodeListCreateView,
    NodeTemplateApplyView,
    NodeTemplateListCreateView,
    ProjectArchiveView,
    ProjectDetailView,
    ProjectListCreateView,
    ProjectMemberCandidatesView,
    ProjectMemberDetailView,
    ProjectMembersView,
)

urlpatterns = [
    path("", ProjectListCreateView.as_view(), name="project-list-create"),
    path("<uuid:project_id>/", ProjectDetailView.as_view(), name="project-detail"),
    path("<uuid:project_id>/archive/", ProjectArchiveView.as_view(), name="project-archive"),
    path("<uuid:project_id>/members/", ProjectMembersView.as_view(), name="project-members"),
    path(
        "<uuid:project_id>/members/available/",
        ProjectMemberCandidatesView.as_view(),
        name="project-member-candidates",
    ),
    path(
        "<uuid:project_id>/members/<uuid:membership_id>/",
        ProjectMemberDetailView.as_view(),
        name="project-member-detail",
    ),
    path("<uuid:project_id>/nodes/", MachineNodeListCreateView.as_view(), name="machine-nodes"),
    path(
        "<uuid:project_id>/nodes/<uuid:node_id>/",
        MachineNodeDetailView.as_view(),
        name="machine-node-detail",
    ),
    path(
        "<uuid:project_id>/nodes/<uuid:node_id>/archive/",
        MachineNodeArchiveView.as_view(),
        name="machine-node-archive",
    ),
    path(
        "<uuid:project_id>/node-templates/",
        NodeTemplateListCreateView.as_view(),
        name="node-template-list-create",
    ),
    path(
        "<uuid:project_id>/node-templates/<uuid:template_id>/apply/",
        NodeTemplateApplyView.as_view(),
        name="node-template-apply",
    ),
]
