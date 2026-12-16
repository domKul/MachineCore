from django.utils import timezone
from rest_framework import serializers

from organizations.models import (
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)


class OrganizationSummarySerializer(serializers.ModelSerializer):
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "locale",
            "timezone",
            "default_currency",
            "is_active",
            "logo_url",
        ]

    def get_logo_url(self, organization):
        if not organization.logo_storage_key:
            return ""
        return f"/api/v1/organizations/{organization.id}/logo/"


class OrganizationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ["name", "locale", "timezone", "default_currency"]
        extra_kwargs = {
            "name": {"required": False},
            "locale": {"required": False},
            "timezone": {"required": False},
            "default_currency": {"required": False},
        }

    def validate_default_currency(self, value):
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise serializers.ValidationError("Podaj trzyznakowy kod waluty.")
        return value


class OrganizationStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class CompanyPurgeSerializer(serializers.Serializer):
    confirmation_name = serializers.CharField(trim_whitespace=False, max_length=200)


class PlatformOrganizationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    owner_email = serializers.EmailField(required=False, allow_blank=True)
    logo = serializers.FileField(required=False, allow_empty_file=False, write_only=True)

    def validate_logo(self, upload):
        from files_notes.storage import detect_content_type

        if upload.size > 2 * 1024 * 1024:
            raise serializers.ValidationError("Logo może mieć maksymalnie 2 MB.")
        sample = upload.read(8192)
        upload.seek(0)
        allowed_types = {"image/png", "image/jpeg", "image/webp"}
        if detect_content_type(sample, upload.name) not in allowed_types:
            raise serializers.ValidationError("Logo musi być obrazem PNG, JPG lub WebP.")
        return upload


class OrganizationMembershipSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    email_verified = serializers.SerializerMethodField()
    must_change_password = serializers.BooleanField(
        source="user.must_change_password", read_only=True
    )

    class Meta:
        model = OrganizationMembership
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "email_verified",
            "must_change_password",
            "role",
            "is_active",
            "joined_at",
            "deactivated_at",
        ]
        read_only_fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "email_verified",
            "must_change_password",
            "joined_at",
            "deactivated_at",
        ]

    def get_email_verified(self, membership):
        return membership.user.email_verified_at is not None


class OrganizationMembershipUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=OrganizationMembership.Role.choices, required=False)
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj rolę lub status członkostwa.")
        return attrs


class OrganizationInvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=OrganizationMembership.Role.choices)


class CompanyUserCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(min_length=10, trim_whitespace=False, write_only=True)
    role = serializers.ChoiceField(
        choices=[
            OrganizationMembership.Role.OWNER,
            OrganizationMembership.Role.ADMIN,
            OrganizationMembership.Role.PROJECT_MANAGER,
            OrganizationMembership.Role.EDITOR,
            OrganizationMembership.Role.OBSERVER,
        ]
    )


class OrganizationInvitationSerializer(serializers.ModelSerializer):
    created_by_email = serializers.EmailField(
        source="created_by.email", read_only=True, default=None
    )
    status = serializers.SerializerMethodField()

    class Meta:
        model = OrganizationInvitation
        fields = [
            "id",
            "email",
            "role",
            "status",
            "expires_at",
            "created_at",
            "created_by_email",
        ]
        read_only_fields = [
            "id",
            "email",
            "role",
            "status",
            "expires_at",
            "created_at",
            "created_by_email",
        ]

    def get_status(self, invitation):
        if invitation.accepted_at:
            return "accepted"
        if invitation.revoked_at:
            return "revoked"
        if invitation.expires_at <= timezone.now():
            return "expired"
        if invitation.claimed_at:
            return "awaiting_email_confirmation"
        return "pending"
