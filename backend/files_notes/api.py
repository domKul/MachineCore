from urllib.parse import quote

from django.core.exceptions import PermissionDenied
from django.db.models import F
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from files_notes.application.workspace import (
    attach_file_to_task,
    create_link,
    create_note,
    delete_file,
    delete_link,
    delete_note,
    detach_file_from_task,
    get_file,
    list_files,
    list_links,
    list_notes,
    move_file,
    record_file_access,
    update_file,
    update_link,
    update_note,
    upload_file,
)
from files_notes.models import FileAsset, Link, Note
from files_notes.previews import (
    OFFICE_PREVIEW_TYPES,
    DocumentPreviewError,
    render_office_preview,
    render_preview_error,
)
from files_notes.serializers import (
    FileMoveSerializer,
    FileSerializer,
    FileTaskAttachmentSerializer,
    FileUpdateSerializer,
    FileUploadSerializer,
    LinkCreateSerializer,
    LinkSerializer,
    LinkUpdateSerializer,
    NoteCreateSerializer,
    NoteSerializer,
    NoteUpdateSerializer,
)
from files_notes.storage import file_path
from organizations.application.access import require_active_context
from projects.application.file_access import folder_resource_scope

PREVIEW_TYPES = OFFICE_PREVIEW_TYPES | {
    "image/png",
    "image/jpeg",
    "image/webp",
    "application/pdf",
    "text/plain",
}


def _folder_id_or_404(*, context, folder_id, write=False):
    scope = folder_resource_scope(context=context, folder_id=folder_id, write=write)
    if scope is None:
        from django.http import Http404

        raise Http404
    return scope


def _file_or_404(*, context, file_id, write=False):
    return get_object_or_404(
        FileAsset.objects.filter(
            id=file_id,
            organization=context.organization,
            state=FileAsset.State.AVAILABLE,
        )
        .select_related("folder", "project", "uploaded_by")
        .filter(
            folder__organization=context.organization,
            project__organization=context.organization,
            folder__project_id=F("project_id"),
        )
    )


def _scoped_file(*, context, file_id, write=False):
    asset = _file_or_404(context=context, file_id=file_id)
    try:
        return get_file(context=context, file_id=asset.id, write=write)
    except PermissionDenied as error:
        from django.http import Http404

        raise Http404 from error


def _note_or_404(*, context, note_id, write=False):
    note = get_object_or_404(
        Note.objects.select_related("folder", "project").filter(
            id=note_id,
            organization=context.organization,
            folder__organization=context.organization,
            project__organization=context.organization,
            folder__project_id=F("project_id"),
        )
    )
    _folder_id_or_404(context=context, folder_id=note.folder_id, write=write)
    return note


def _link_or_404(*, context, link_id, write=False):
    link = get_object_or_404(
        Link.objects.select_related("folder", "project").filter(
            id=link_id,
            organization=context.organization,
            folder__organization=context.organization,
            project__organization=context.organization,
            folder__project_id=F("project_id"),
        )
    )
    _folder_id_or_404(context=context, folder_id=link.folder_id, write=write)
    return link


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def folder_files_view(request, folder_id):
    context = require_active_context(request)
    _folder_id_or_404(context=context, folder_id=folder_id, write=request.method == "POST")
    if request.method == "GET":
        files = list_files(context=context, folder_id=folder_id)
        return Response({"files": FileSerializer(files, many=True).data})
    serializer = FileUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    asset = upload_file(
        context=context,
        folder_id=folder_id,
        upload=serializer.validated_data["file"],
        description=serializer.validated_data.get("description", ""),
    )
    return Response(FileSerializer(asset).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def file_detail_view(request, file_id):
    context = require_active_context(request)
    asset = _scoped_file(context=context, file_id=file_id, write=request.method != "GET")
    if request.method == "GET":
        return Response(FileSerializer(asset).data)
    if request.method == "DELETE":
        delete_file(context=context, asset=asset)
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = FileUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_file(context=context, asset=asset, **serializer.validated_data)
    asset.refresh_from_db()
    return Response(FileSerializer(asset).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def file_move_view(request, file_id):
    context = require_active_context(request)
    asset = _scoped_file(context=context, file_id=file_id, write=True)
    serializer = FileMoveSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    moved = move_file(
        context=context,
        asset=asset,
        destination_folder_id=serializer.validated_data["folder_id"],
    )
    moved.refresh_from_db()
    return Response(FileSerializer(moved).data)


def _file_response(request, file_id, *, preview):
    context = require_active_context(request)
    asset = _scoped_file(context=context, file_id=file_id)
    try:
        path = file_path(organization_id=asset.organization_id, storage_key=asset.storage_key)
        handle = path.open("rb")
    except FileNotFoundError as error:
        from django.http import Http404

        raise Http404 from error
    try:
        record_file_access(context=context, asset=asset, preview=preview)
    except Exception:
        handle.close()
        raise
    content_type = asset.detected_content_type or "application/octet-stream"
    if preview and content_type in OFFICE_PREVIEW_TYPES:
        handle.close()
        try:
            body = render_office_preview(path, content_type, asset.original_name)
        except DocumentPreviewError:
            body = render_preview_error(asset.original_name)
        response = HttpResponse(body, content_type="text/html; charset=utf-8")
        response["Content-Disposition"] = "inline"
        response["X-Frame-Options"] = "SAMEORIGIN"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = (
            "sandbox; default-src 'none'; style-src 'unsafe-inline'"
        )
        response["Cache-Control"] = "private, no-store"
        return response
    inline = preview and content_type in PREVIEW_TYPES
    response = FileResponse(
        handle,
        as_attachment=not inline,
        filename=asset.original_name,
        content_type=content_type,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    if preview and inline:
        response["X-Frame-Options"] = "SAMEORIGIN"
        if content_type == "application/pdf":
            # Chrome's built-in PDF viewer is blocked by sandbox on either the
            # iframe or response CSP. Restrict embedding to this origin instead.
            response["Content-Security-Policy"] = "frame-ancestors 'self'"
        else:
            response["Content-Security-Policy"] = (
                "sandbox; default-src 'none'; style-src 'unsafe-inline'"
            )
    else:
        response["Content-Security-Policy"] = (
            "sandbox; default-src 'none'; style-src 'unsafe-inline'"
        )
    if preview and not inline:
        response["Content-Disposition"] = (
            f"attachment; filename*=UTF-8''{quote(asset.original_name)}"
        )
    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def file_download_view(request, file_id):
    return _file_response(request, file_id, preview=False)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def file_preview_view(request, file_id):
    return _file_response(request, file_id, preview=True)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def file_attach_view(request, file_id):
    context = require_active_context(request)
    asset = _scoped_file(context=context, file_id=file_id, write=True)
    serializer = FileTaskAttachmentSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    attachment = attach_file_to_task(context=context, asset=asset, **serializer.validated_data)
    return Response(
        {"id": str(attachment.id), "task_id": str(attachment.task_id)},
        status=status.HTTP_201_CREATED,
    )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def file_detach_view(request, file_id, task_id):
    context = require_active_context(request)
    asset = _scoped_file(context=context, file_id=file_id, write=True)
    detach_file_from_task(context=context, asset=asset, task_id=task_id)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def folder_notes_view(request, folder_id):
    context = require_active_context(request)
    _folder_id_or_404(context=context, folder_id=folder_id, write=request.method == "POST")
    if request.method == "GET":
        return Response(
            {
                "notes": NoteSerializer(
                    list_notes(context=context, folder_id=folder_id), many=True
                ).data
            }
        )
    serializer = NoteCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    note = create_note(context=context, folder_id=folder_id, **serializer.validated_data)
    return Response(NoteSerializer(note).data, status=status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def note_detail_view(request, note_id):
    context = require_active_context(request)
    note = _note_or_404(context=context, note_id=note_id, write=True)
    if request.method == "DELETE":
        delete_note(context=context, note=note)
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = NoteUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_note(context=context, note=note, **serializer.validated_data)
    note.refresh_from_db()
    return Response(NoteSerializer(note).data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def folder_links_view(request, folder_id):
    context = require_active_context(request)
    _folder_id_or_404(context=context, folder_id=folder_id, write=request.method == "POST")
    if request.method == "GET":
        return Response(
            {
                "links": LinkSerializer(
                    list_links(context=context, folder_id=folder_id), many=True
                ).data
            }
        )
    serializer = LinkCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    link = create_link(context=context, folder_id=folder_id, **serializer.validated_data)
    return Response(LinkSerializer(link).data, status=status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def link_detail_view(request, link_id):
    context = require_active_context(request)
    link = _link_or_404(context=context, link_id=link_id, write=True)
    if request.method == "DELETE":
        delete_link(context=context, link=link)
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = LinkUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_link(context=context, link=link, **serializer.validated_data)
    link.refresh_from_db()
    return Response(LinkSerializer(link).data)
