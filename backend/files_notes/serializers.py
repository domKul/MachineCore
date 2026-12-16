from rest_framework import serializers

from files_notes.models import FileAsset, Link, Note
from files_notes.previews import OFFICE_PREVIEW_TYPES


class FileUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)


class FileSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.SerializerMethodField()
    can_preview = serializers.SerializerMethodField()
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = FileAsset
        fields = [
            "id",
            "folder_id",
            "original_name",
            "description",
            "declared_content_type",
            "detected_content_type",
            "size_bytes",
            "uploaded_by_name",
            "uploaded_at",
            "updated_at",
            "can_preview",
            "attachments",
        ]
        read_only_fields = fields

    def get_uploaded_by_name(self, asset):
        return (
            (asset.uploaded_by.get_full_name() or asset.uploaded_by.email)
            if asset.uploaded_by
            else "Usunięte konto"
        )

    def get_can_preview(self, asset):
        return asset.detected_content_type in OFFICE_PREVIEW_TYPES | {
            "image/png",
            "image/jpeg",
            "image/webp",
            "application/pdf",
            "text/plain",
        }

    def get_attachments(self, asset):
        return [
            {"task_id": str(attachment.task_id), "task_title": attachment.task.title}
            for attachment in asset.attachments.all()
        ]


class FileUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, trim_whitespace=True, required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj nazwę lub opis pliku.")
        return attrs


class FileMoveSerializer(serializers.Serializer):
    folder_id = serializers.UUIDField()


class FileTaskAttachmentSerializer(serializers.Serializer):
    task_id = serializers.UUIDField()


class NoteSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Note
        fields = [
            "id",
            "folder_id",
            "title",
            "content",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, note):
        return (
            (note.created_by.get_full_name() or note.created_by.email)
            if note.created_by
            else "Usunięte konto"
        )


class NoteCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, trim_whitespace=True)
    content = serializers.CharField(max_length=50000, trim_whitespace=False)


class NoteUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, trim_whitespace=True, required=False)
    content = serializers.CharField(max_length=50000, trim_whitespace=False, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj tytuł lub treść notatki.")
        return attrs


class LinkSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Link
        fields = [
            "id",
            "folder_id",
            "title",
            "description",
            "url",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, link):
        return (
            (link.created_by.get_full_name() or link.created_by.email)
            if link.created_by
            else "Usunięte konto"
        )


class LinkCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    url = serializers.URLField(max_length=2048)


class LinkUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, trim_whitespace=True, required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    url = serializers.URLField(max_length=2048, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj tytuł, opis lub adres linku.")
        return attrs
