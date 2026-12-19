from django.urls import path

from organizations import api

urlpatterns = [
    path("", api.organization_list_view, name="organization-list"),
    path("switch/", api.organization_switch_view, name="organization-switch"),
    path("active/", api.active_organization_view, name="organization-active"),
    path("active/members/", api.organization_member_list_view, name="organization-members"),
    path(
        "active/members/<uuid:membership_id>/",
        api.organization_member_detail_view,
        name="organization-member-detail",
    ),
    path(
        "active/invitations/",
        api.organization_invitation_list_view,
        name="organization-invitations",
    ),
    path(
        "active/invitations/<uuid:invitation_id>/",
        api.organization_invitation_delete_view,
        name="organization-invitation-delete",
    ),
    path(
        "active/invitations/<uuid:invitation_id>/revoke/",
        api.organization_invitation_revoke_view,
        name="organization-invitation-revoke",
    ),
    path(
        "active/invitations/<uuid:invitation_id>/resend/",
        api.organization_invitation_resend_view,
        name="organization-invitation-resend",
    ),
    path(
        "platform/",
        api.platform_organization_create_view,
        name="platform-organization-create",
    ),
    path(
        "platform/<uuid:organization_id>/status/",
        api.platform_organization_status_view,
        name="platform-organization-status",
    ),
    path(
        "platform/<uuid:organization_id>/",
        api.platform_organization_delete_view,
        name="platform-organization-delete",
    ),
    path(
        "<uuid:organization_id>/logo/",
        api.organization_logo_view,
        name="organization-logo",
    ),
]
