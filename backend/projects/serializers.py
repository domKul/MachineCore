from rest_framework import serializers

from projects.models import Folder, MapNodePosition, Project, ProjectMembership, Task


class InitialFolderSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)


class ProjectCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=8000)
    folders = InitialFolderSerializer(many=True, required=False, default=list)


class ProjectUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True, required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=8000)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj nazwę lub opis projektu.")
        return attrs


class FolderOrderSerializer(serializers.Serializer):
    folder_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=True)


class ProjectSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ["id", "name", "description", "is_archived", "created_at", "updated_at"]
        read_only_fields = fields


class FolderCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)


class FolderUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True, required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=4000)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj nazwę lub opis folderu.")
        return attrs


class FolderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Folder
        fields = [
            "id",
            "project_id",
            "name",
            "description",
            "sort_order",
            "is_archived",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=240, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=8000)


class TaskUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=240, trim_whitespace=True, required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=8000)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj tytuł lub opis zadania.")
        return attrs


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = [
            "id",
            "project_id",
            "folder_id",
            "title",
            "description",
            "is_completed",
            "is_archived",
            "created_by_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ArchiveSerializer(serializers.Serializer):
    archived = serializers.BooleanField()


class TaskCompleteSerializer(serializers.Serializer):
    completed = serializers.BooleanField()


class MapNodePositionInputSerializer(serializers.Serializer):
    node_kind = serializers.ChoiceField(choices=MapNodePosition.NodeKind.choices)
    node_id = serializers.UUIDField()
    x = serializers.FloatField(min_value=-100000, max_value=100000)
    y = serializers.FloatField(min_value=-100000, max_value=100000)


class MapLayoutSerializer(serializers.Serializer):
    positions = MapNodePositionInputSerializer(many=True)


class ProjectMemberCreateSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(min_value=1)


class ProjectMemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    name = serializers.SerializerMethodField()
    organization_role = serializers.SerializerMethodField()

    class Meta:
        model = ProjectMembership
        fields = ["id", "user_id", "email", "name", "organization_role", "joined_at"]
        read_only_fields = fields

    def get_name(self, membership):
        return membership.user.get_full_name() or membership.user.email

    def get_organization_role(self, membership):
        return self.context.get("organization_roles", {}).get(membership.user_id)


class ProjectMemberCandidateSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    name = serializers.CharField(read_only=True)
    role = serializers.CharField(read_only=True)
