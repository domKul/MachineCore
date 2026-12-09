from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import serializers

from projects.models import (
    MachineNode,
    MachineNodeKind,
    NodeTemplate,
    Project,
    ProjectMembership,
    ProjectRole,
    ProjectStatus,
)

User = get_user_model()


class ProjectCreateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=64)
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    customer_name = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default=""
    )
    status = serializers.ChoiceField(choices=ProjectStatus.choices, default=ProjectStatus.DRAFT)
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    budget = serializers.DecimalField(
        max_digits=16, decimal_places=2, required=False, allow_null=True
    )
    budget_currency = serializers.RegexField(r"^[A-Za-z]{3}$", default="PLN")

    def validate_code(self, value):
        value = value.strip().upper()
        if not value:
            raise serializers.ValidationError("Kod projektu jest wymagany.")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Nazwa projektu jest wymagana.")
        return value

    def validate(self, attrs):
        start = attrs.get("start_date")
        due = attrs.get("due_date")
        if start and due and due < start:
            raise serializers.ValidationError(
                {"due_date": "Termin nie może poprzedzać rozpoczęcia."}
            )
        budget = attrs.get("budget")
        if budget is not None and budget < 0:
            raise serializers.ValidationError({"budget": "Budżet nie może być ujemny."})
        attrs["budget_currency"] = attrs.get("budget_currency", "PLN").upper()
        return attrs


class ProjectUpdateSerializer(ProjectCreateSerializer):
    code = serializers.CharField(max_length=64, required=False)
    name = serializers.CharField(max_length=200, required=False)
    status = serializers.ChoiceField(choices=ProjectStatus.choices, required=False)
    budget_currency = serializers.RegexField(r"^[A-Za-z]{3}$", required=False)
    expected_version = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        expected_version = attrs.pop("expected_version")
        if len(attrs) == 0:
            raise serializers.ValidationError("Podaj co najmniej jedno pole do zmiany.")
        if "start_date" in attrs and "due_date" in attrs:
            start = attrs["start_date"]
            due = attrs["due_date"]
        else:
            project = self.context["project"]
            start = attrs.get("start_date", project.start_date)
            due = attrs.get("due_date", project.due_date)
        if start and due and due < start:
            raise serializers.ValidationError(
                {"due_date": "Termin nie może poprzedzać rozpoczęcia."}
            )
        if attrs.get("budget") is not None and attrs["budget"] < 0:
            raise serializers.ValidationError({"budget": "Budżet nie może być ujemny."})
        if "code" in attrs:
            attrs["code"] = attrs["code"].strip().upper()
        if "name" in attrs:
            attrs["name"] = attrs["name"].strip()
        if "budget_currency" in attrs:
            attrs["budget_currency"] = attrs["budget_currency"].upper()
        attrs["expected_version"] = expected_version
        return attrs


class ProjectReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = [
            "id",
            "code",
            "name",
            "description",
            "customer_name",
            "status",
            "start_date",
            "due_date",
            "budget",
            "budget_currency",
            "archived_at",
            "version",
            "created_at",
            "updated_at",
        ]


class ProjectArchiveSerializer(serializers.Serializer):
    expected_version = serializers.IntegerField(min_value=1)


class ProjectMemberCreateSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    role = serializers.ChoiceField(choices=ProjectRole.choices)

    def validate_user_id(self, value):
        if not User.objects.filter(pk=value, is_active=True).exists():
            raise serializers.ValidationError("Aktywne konto użytkownika nie istnieje.")
        return value


class ProjectMemberReadSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)

    class Meta:
        model = ProjectMembership
        fields = ["id", "user_id", "email", "first_name", "last_name", "role", "is_active"]


class MachineNodeCreateSerializer(serializers.Serializer):
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    kind = serializers.ChoiceField(choices=MachineNodeKind.choices)
    name = serializers.CharField(max_length=200)
    technical_tag = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default=""
    )
    quantity = serializers.DecimalField(
        max_digits=16, decimal_places=4, min_value=0, default=Decimal("1.0000")
    )
    unit = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    sort_order = serializers.IntegerField(min_value=0, default=0)

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Ilość musi być większa od zera.")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Nazwa elementu jest wymagana.")
        return value


class MachineNodeUpdateSerializer(MachineNodeCreateSerializer):
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    kind = serializers.ChoiceField(choices=MachineNodeKind.choices, required=False)
    name = serializers.CharField(max_length=200, required=False)
    quantity = serializers.DecimalField(
        max_digits=16, decimal_places=4, min_value=0, required=False
    )
    sort_order = serializers.IntegerField(min_value=0, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj co najmniej jedno pole do zmiany.")
        if "quantity" in attrs and attrs["quantity"] <= 0:
            raise serializers.ValidationError({"quantity": "Ilość musi być większa od zera."})
        return attrs


class MachineNodeReadSerializer(serializers.ModelSerializer):
    parent_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = MachineNode
        fields = [
            "id",
            "project_id",
            "parent_id",
            "kind",
            "name",
            "technical_tag",
            "quantity",
            "unit",
            "sort_order",
            "is_archived",
            "created_at",
            "updated_at",
        ]


class NodeTemplateCreateSerializer(serializers.Serializer):
    node_id = serializers.UUIDField()
    name = serializers.CharField(max_length=160)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Nazwa wzorca jest wymagana.")
        return value


class NodeTemplateReadSerializer(serializers.ModelSerializer):
    node_count = serializers.SerializerMethodField()
    root_kind = serializers.SerializerMethodField()

    class Meta:
        model = NodeTemplate
        fields = ["id", "name", "version", "node_count", "root_kind", "created_at", "updated_at"]

    def get_node_count(self, template):
        return len(template.structure) if isinstance(template.structure, list) else 0

    def get_root_kind(self, template):
        if isinstance(template.structure, list) and template.structure:
            return template.structure[0].get("kind")
        return None


class NodeTemplateApplySerializer(serializers.Serializer):
    parent_id = serializers.UUIDField(required=False, allow_null=True)
