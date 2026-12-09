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
]
