from django.contrib import admin

from identity.models import EmailVerificationToken, OrganizationInvitation, OrganizationMembership


class ReadOnlyIdentityAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(ReadOnlyIdentityAdmin):
    list_display = ("organization", "user", "role", "is_active", "joined_at")
    list_filter = ("role", "is_active")
    search_fields = ("organization__name", "user__email")


@admin.register(OrganizationInvitation)
class OrganizationInvitationAdmin(ReadOnlyIdentityAdmin):
    list_display = (
        "organization",
        "email",
        "role",
        "created_at",
        "expires_at",
        "accepted_at",
        "revoked_at",
    )
    list_filter = ("role",)
    search_fields = ("organization__name", "email")
    exclude = ("token_hash",)


@admin.register(EmailVerificationToken)
class EmailVerificationTokenAdmin(ReadOnlyIdentityAdmin):
    list_display = ("user", "created_at", "expires_at", "used_at")
    search_fields = ("user__email",)
    exclude = ("token_hash",)
