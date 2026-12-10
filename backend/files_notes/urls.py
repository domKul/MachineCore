from django.urls import path

from files_notes import api

urlpatterns = [
    path("folders/<uuid:folder_id>/files/", api.folder_files_view, name="folder-files"),
    path("files/<uuid:file_id>/", api.file_detail_view, name="file-detail"),
    path("files/<uuid:file_id>/move/", api.file_move_view, name="file-move"),
    path("files/<uuid:file_id>/download/", api.file_download_view, name="file-download"),
    path("files/<uuid:file_id>/preview/", api.file_preview_view, name="file-preview"),
    path("files/<uuid:file_id>/attachments/", api.file_attach_view, name="file-attach"),
    path(
        "files/<uuid:file_id>/attachments/<uuid:task_id>/", api.file_detach_view, name="file-detach"
    ),
    path("folders/<uuid:folder_id>/notes/", api.folder_notes_view, name="folder-notes"),
    path("notes/<uuid:note_id>/", api.note_detail_view, name="note-detail"),
    path("folders/<uuid:folder_id>/links/", api.folder_links_view, name="folder-links"),
    path("links/<uuid:link_id>/", api.link_detail_view, name="link-detail"),
]
