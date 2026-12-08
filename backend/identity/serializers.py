from django.contrib.auth import get_user_model, password_validation
from django.utils.text import slugify
from rest_framework import serializers

from identity.models import OrganizationMembership, OrganizationRole
from organizations.models import Organization

User = get_user_model()


class CredentialsSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate_email(self, value):
        return value.strip().lower()


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False, write_only=True)
    new_password = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(trim_whitespace=False, write_only=True)


class EmailVerificationRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


class EmailVerificationConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()


class InvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(required=False, trim_whitespace=False, write_only=True)


class OrganizationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    slug = serializers.SlugField(max_length=80, required=False, allow_blank=True)

    def validate(self, attrs):
        slug = attrs.get("slug") or slugify(attrs["name"])
        if not slug:
            raise serializers.ValidationError(
                {"slug": "Podaj nazwę organizacji z literami lub cyframi."}
            )
        if Organization.objects.filter(slug=slug).exists():
            raise serializers.ValidationError(
                {"slug": "Ten identyfikator organizacji jest zajęty."}
            )
        attrs["slug"] = slug
        return attrs


class OrganizationReadSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    is_current = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "locale",
            "time_zone",
            "default_currency",
            "role",
            "is_current",
        ]

    def get_role(self, organization):
        return self.context["memberships"][organization.pk].role

    def get_is_current(self, organization):
        request = self.context["request"]
        return (
            str(getattr(request, "active_organization", None).pk) == str(organization.pk)
            if getattr(request, "active_organization", None)
            else False
        )


class MembershipReadSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)

    class Meta:
        model = OrganizationMembership
        fields = [
            "id",
            "user_id",
            "email",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "joined_at",
        ]


class MembershipUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=OrganizationRole.choices, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj rolę lub status członkostwa do zmiany.")
        return attrs


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=OrganizationRole.choices)

    def validate_email(self, value):
        return value.strip().lower()
