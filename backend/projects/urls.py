from django.urls import path

from projects import api

urlpatterns = [
    path("", api.project_list_create_view, name="project-list-create"),
    path("lifecycle/", api.project_lifecycle_view, name="project-lifecycle"),
    path("<uuid:project_id>/", api.project_detail_view, name="project-detail"),
    path("<uuid:project_id>/archive/", api.project_archive_view, name="project-archive"),
    path("<uuid:project_id>/folders/", api.project_folder_list_create_view, name="project-folders"),
    path(
        "<uuid:project_id>/folders/reorder/",
        api.project_folder_reorder_view,
        name="project-folders-reorder",
    ),
    path("<uuid:project_id>/map-layout/", api.project_map_layout_view, name="project-map-layout"),
    path("<uuid:project_id>/members/", api.project_member_list_create_view, name="project-members"),
    path(
        "<uuid:project_id>/members/<uuid:membership_id>/",
        api.project_member_detail_view,
        name="project-member-detail",
    ),
    path("folders/<uuid:folder_id>/", api.folder_detail_view, name="folder-detail"),
    path("folders/<uuid:folder_id>/archive/", api.folder_archive_view, name="folder-archive"),
    path("folders/<uuid:folder_id>/tasks/", api.folder_task_list_create_view, name="folder-tasks"),
    path("tasks/<uuid:task_id>/", api.task_detail_view, name="task-detail"),
    path("tasks/<uuid:task_id>/complete/", api.task_complete_view, name="task-complete"),
    path("tasks/<uuid:task_id>/archive/", api.task_archive_view, name="task-archive"),
]
